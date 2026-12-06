from __future__ import annotations

import ast
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import Final

type Handler = ast.FunctionDef | ast.AsyncFunctionDef

_ROUTES: Final = frozenset({"get", "post", "put", "delete", "patch", "head", "options", "api_route"})
_METRIC_FACTORIES: Final = frozenset({"prometheus_client.Counter", "prometheus_client.Histogram", "prometheus_client.Summary"})
_HTTP_METRICS: Final = frozenset({"http_requests_total", "http_request_total", "http_request_duration_seconds",
                                "http_request_exceptions_total", "http_request_by_endpoint_total"})
_TEMPLATES: Final = frozenset({"starlette.templating.Jinja2Templates", "fastapi.templating.Jinja2Templates"})
_SHARED_KEYS: Final = frozenset({"user", "current_user", "g", "session", "flashes", "flashed_messages",
                                "get_flashed_messages", "url_for", "url_builder"})


@dataclass(frozen=True, slots=True, order=True)
class WebObservation:
    line: int
    handler: str
    target: str


@dataclass(frozen=True, slots=True)
class WebObservations:
    request_metrics: tuple[WebObservation, ...]
    manual_context: tuple[WebObservation, ...]


@dataclass(frozen=True, slots=True)
class Definitions:
    imports: Mapping[str, str]
    objects: Mapping[str, ast.Call]
    functions: Mapping[str, Handler]


def _qualified(node: ast.expr, bindings: Mapping[str, str]) -> str:
    match node:
        case ast.Name(id=name):
            return bindings.get(name, "")
        case ast.Attribute(value=value, attr=attribute):
            parent = _qualified(value, bindings)
            return f"{parent}.{attribute}" if parent else ""
        case _:
            return ""


def _local(nodes: list[ast.stmt]) -> Iterator[ast.AST]:
    pending: list[ast.AST] = list(reversed(nodes))
    while pending:
        node = pending.pop()
        yield node
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            pending.extend(reversed(list(ast.iter_child_nodes(node))))


def _definitions(module: ast.Module) -> Definitions:
    bindings: dict[str, list[str | ast.Call | Handler | None]] = {}
    for node in _local(module.body):
        match node:
            case ast.Import(names=aliases):
                for alias in aliases:
                    head = alias.name.partition(".")[0]
                    bindings.setdefault(alias.asname or head, []).append(alias.name if alias.asname else head)
            case ast.ImportFrom(module=source, level=0, names=aliases) if source:
                if any(alias.name == "*" for alias in aliases):
                    return Definitions({}, {}, {})
                for alias in aliases:
                    bindings.setdefault(alias.asname or alias.name, []).append(f"{source}.{alias.name}")
            case ast.Assign(targets=[ast.Name(id=name)], value=ast.Call() as call) if node in module.body:
                bindings.setdefault(name, []).append(call)
            case ast.Name(id=name, ctx=ast.Store() | ast.Del()):
                bindings.setdefault(name, []).append(None)
            case ast.FunctionDef(name=name) | ast.AsyncFunctionDef(name=name) if node in module.body:
                bindings.setdefault(name, []).append(node)
            case ast.ClassDef(name=name) | ast.ExceptHandler(name=str(name)) | ast.MatchAs(name=str(name)) | ast.MatchStar(name=str(name)):
                bindings.setdefault(name, []).append(None)
    imports: dict[str, str] = {}
    objects: dict[str, ast.Call] = {}
    functions: dict[str, Handler] = {}
    for name, entries in bindings.items():
        match entries:
            case [str(qualified)]:
                imports[name] = qualified
            case [ast.Call() as call, None]:
                objects[name] = call
            case [ast.FunctionDef() | ast.AsyncFunctionDef() as function]:
                functions[name] = function
    return Definitions(imports, objects, functions)


def _literal_keys(expression: ast.expr) -> frozenset[str] | None:
    if not isinstance(expression, ast.Dict):
        return None
    keys: set[str] = set()
    for key in expression.keys:
        if not isinstance(key, ast.Constant) or not isinstance(key.value, str):
            return None
        keys.add(key.value)
    return frozenset(keys)


def _context_keys(call: ast.Call, definitions: Definitions) -> frozenset[str] | None:
    if any(kw.arg is None or kw.arg == "env" for kw in call.keywords) or len(call.args) > 1:
        return None
    processors = next((kw.value for kw in call.keywords if kw.arg == "context_processors"), None)
    match processors:
        case None | ast.Constant(value=None):
            return frozenset()
        case ast.List(elts=items) | ast.Tuple(elts=items):
            keys: set[str] = set()
            for item in items:
                if not isinstance(item, ast.Name):
                    return None
                fn = definitions.functions.get(item.id)
                match fn:
                    case ast.FunctionDef(decorator_list=[], body=[ast.Return(value=ast.expr() as value)]):
                        if (current := _literal_keys(value)) is None:
                            return None
                        keys.update(current)
                    case _:
                        return None
            return frozenset(keys)
        case _:
            return None


def route_observations(module: ast.Module) -> WebObservations:
    """Return resolved Q07/Q08 witnesses; an empty observation is not a passing grade."""
    definitions = _definitions(module)
    targets = {name: _qualified(call.func, definitions.imports) for name, call in definitions.objects.items()}
    routers = {name for name, qual in targets.items() if qual in {"fastapi.FastAPI", "fastapi.APIRouter"}}
    metrics: dict[str, str] = {}
    templates: dict[str, frozenset[str]] = {}
    for name, call in definitions.objects.items():
        if targets[name] in _METRIC_FACTORIES:
            declared = [kw.value for kw in call.keywords if kw.arg == "name"]
            match (call.args, declared):
                case ([ast.Constant(value=str(metric)), *_], []) | ([], [ast.Constant(value=str(metric))]) if metric in _HTTP_METRICS:
                    metrics[name] = metric
        if targets[name] in _TEMPLATES and (keys := _context_keys(call, definitions)) is not None:
            templates[name] = keys
    manual_metrics: set[WebObservation] = set()
    manual_context: set[WebObservation] = set()
    for handler in definitions.functions.values():
        if not any(isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute)
                   and isinstance(d.func.value, ast.Name) and d.func.value.id in routers
                   and d.func.attr in _ROUTES for d in handler.decorator_list):
            continue
        nodes = tuple(_local(handler.body))
        local = {node.id for node in nodes if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del))}
        local.update(arg.arg for arg in ast.walk(handler.args) if isinstance(arg, ast.arg))
        for node in nodes:
            match node:
                case ast.Call(func=ast.Attribute(value=receiver, attr="inc" | "observe" | "time")):
                    match receiver:
                        case ast.Call(func=ast.Attribute(value=ast.Name(id=name), attr="labels")) | ast.Name(id=name):
                            if name in metrics and name not in local:
                                manual_metrics.add(WebObservation(node.lineno, handler.name, metrics[name]))
                case ast.Call(func=ast.Attribute(value=ast.Name(id=name), attr="TemplateResponse"), args=args, keywords=keywords) if name in templates and name not in local:
                    context = next((kw.value for kw in keywords if kw.arg == "context"), None)
                    if context is None:
                        if len(args) >= 3:
                            context = args[2]
                        elif len(args) == 2 and isinstance(args[0], ast.Constant):
                            context = args[1]
                    keys = _literal_keys(context) if context is not None else None
                    if keys is not None:
                        manual_context.update(WebObservation(node.lineno, handler.name, key)
                                              for key in (keys & _SHARED_KEYS) - templates[name])
    return WebObservations(tuple(sorted(manual_metrics)), tuple(sorted(manual_context)))
