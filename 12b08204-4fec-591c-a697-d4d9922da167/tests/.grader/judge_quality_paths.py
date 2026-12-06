from __future__ import annotations

import ast
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

from judge_call_paths import Source, _cover, _dotted, _qualified
from judge_evidence import Span
from judge_request_paths import request_path_spans

_METHODS: Final = frozenset({"get", "post", "put", "delete", "patch", "head", "options", "trace", "route", "api_route"})
_REGISTERS: Final = frozenset({"add_route", "add_api_route", "Route", "APIRoute"})
_INSTALLERS: Final = frozenset({"instrument", "add_middleware", "middleware"})
_METRIC_METHODS: Final = frozenset({"inc", "observe", "time", "labels"})
_OPERATIONS: Final = frozenset({
    "query_params", "query_string", "parse_qs", "parse_qsl", "Form", "Query",
    "JSONResponse", "ORJSONResponse", "UJSONResponse", "jsonable_encoder",
    "default_response_class", "response_class",
    "Instrumentator", "Counter", "Histogram", "Summary",
    "TemplateResponse", "Jinja2Templates", "context_processors",
})
_DUMPS: Final = frozenset({"json.dumps", "orjson.dumps", "ujson.dumps"})


@dataclass(frozen=True, slots=True)
class Definition:
    source: Source
    module: str
    statement: ast.stmt


def _names(statement: ast.stmt) -> tuple[str, ...]:
    match statement:
        case ast.FunctionDef(name=name) | ast.AsyncFunctionDef(name=name) | ast.ClassDef(name=name):
            return (name,)
        case ast.Assign(targets=targets):
            return tuple(target.id for target in targets if isinstance(target, ast.Name))
        case ast.AnnAssign(target=ast.Name(id=name), value=ast.expr()):
            return (name,)
        case _:
            return ()


def _terms(statement: ast.AST, bindings: Mapping[str, str]) -> set[str]:
    terms: set[str] = set()
    for node in ast.walk(statement):
        match node:
            case ast.Name(id=name):
                terms.add(bindings.get(name, name).rsplit(".", 1)[-1])
            case ast.Attribute(attr=name) | ast.Constant(value=str(name)) | ast.keyword(arg=str(name)):
                terms.add(name)
            case ast.Call(func=ast.Attribute(attr="form")):
                terms.add("query_params")
            case ast.Call(func=fn) if _qualified(fn, "", bindings) == "jinja2.Environment":
                terms.add("Jinja2Templates")
    return terms


def _registration_args(node: ast.Call) -> tuple[ast.expr, ...]:
    if _dotted(node.func).rsplit(".", 1)[-1] not in _REGISTERS:
        return ()
    return (*node.args[1:2], *(entry.value for entry in node.keywords if entry.arg == "endpoint"))


def _decorated_route(statement: ast.stmt) -> bool:
    return any(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and any(
        isinstance(decorator, ast.Call) and _dotted(decorator.func).rsplit(".", 1)[-1] in _METHODS
        for decorator in node.decorator_list
    ) for node in ast.walk(statement))


def _resolve(expression: ast.AST, origin: Definition, bindings: Mapping[str, str]) -> tuple[str, ...]:
    match expression:
        case ast.Call(func=ast.Name(id="getattr"), args=[base, ast.Constant(value=str(member)), *_]):
            name = _qualified(ast.Attribute(value=base, attr=member), origin.module, bindings)
        case _:
            name = _qualified(expression, origin.module, bindings)
    return (name,) if name else ()


def _dependencies(definition: Definition, bindings: Mapping[str, str], known: set[str]) -> set[str]:
    result: set[str] = set()
    for node in ast.walk(definition.statement):
        match node:
            case ast.Name(id=name, ctx=ast.Load()) if name in bindings:
                result.add(bindings[name])
            case ast.Call(func=fn):
                result.update(_resolve(fn, definition, bindings))
            case ast.Attribute(value=receiver, attr=method) if method in _METRIC_METHODS:
                result.update(_resolve(receiver, definition, bindings))
            case ast.Attribute():
                result.update(_resolve(node, definition, bindings))
            case ast.keyword(arg="env" | "context_processors", value=value):
                for operand in ast.walk(value):
                    result.update(_resolve(operand, definition, bindings))
    return result & known


def _returns_serialized(statement: ast.stmt, imports: Mapping[str, str]) -> bool:
    nodes = tuple(ast.walk(statement))
    returned = {name.id for node in nodes if isinstance(node, ast.Return) and node.value is not None
                for name in ast.walk(node.value) if isinstance(name, ast.Name)}
    for node in nodes:
        match node:
            case ast.Return(value=ast.Call(func=fn)):
                if _qualified(fn, "", imports) in _DUMPS:
                    return True
            case ast.Assign(targets=[ast.Name(id=name)], value=ast.Call(func=fn)) if name in returned:
                if _qualified(fn, "", imports) in _DUMPS:
                    return True
    return False


def _root_spans(sources: Mapping[str, Source], index: Mapping[str, Definition],
                imports: Mapping[str, Mapping[str, str]]) -> tuple[set[str], set[Span]]:
    roots: set[str] = set()
    registrations: set[Span] = set()
    for symbol, definition in index.items():
        if _decorated_route(definition.statement):
            roots.add(symbol)
    for module, source in sources.items():
        for statement in source.tree.body:
            definition = Definition(source, module, statement)
            for node in ast.walk(statement):
                if not isinstance(node, ast.Call):
                    continue
                callback_roots = {name for arg in _registration_args(node)
                                  for name in _resolve(arg, definition, imports[module]) if name in index}
                if callback_roots:
                    roots.update(callback_roots)
                    registrations.add(Span(source.path, node.lineno, node.end_lineno or node.lineno))
                if _dotted(node.func).rsplit(".", 1)[-1] in _INSTALLERS:
                    roots.update(f"{module}.{name}" for name in _names(statement))
                    registrations.add(Span(source.path, node.lineno, node.end_lineno or node.lineno))
                if isinstance(node.func, ast.Attribute) and _dotted(node.func.value).endswith(".globals"):
                    registrations.add(_cover(source.path, statement))
                    roots.update(_dependencies(definition, imports[module], set(index)))
                    used = {part.id for part in ast.walk(statement) if isinstance(part, ast.Name)}
                    registrations.update(_cover(source.path, stmt) for stmt, pairs in source.imports
                                         if any(bound in used for _, bound in pairs))
    return roots, registrations


def quality_path_spans(sources: Mapping[str, Source]) -> set[Span]:
    """Keep route bodies and trace their reachable quality-related bindings without importing the submission."""
    index: dict[str, Definition] = {}
    imports = {module: {bound: qualified for _, pairs in source.imports for qualified, bound in pairs}
               for module, source in sources.items()}
    for module, source in sources.items():
        for statement in source.tree.body:
            for name in _names(statement):
                index[f"{module}.{name}"] = Definition(source, module, statement)
    roots, spans = _root_spans(sources, index, imports)
    known = set(index)
    edges = {name: _dependencies(definition, imports[definition.module], known)
             for name, definition in index.items()}
    relevant = {name for name, definition in index.items()
                if _terms(definition.statement, imports[definition.module]) & _OPERATIONS
                or _returns_serialized(definition.statement, imports[definition.module])}
    while additions := {name for name, targets in edges.items() if name not in relevant and targets & relevant}:
        relevant.update(additions)

    pending = list(roots)
    seen: set[str] = set()
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        seen.add(name)
        definition = index[name]
        spans.add(_cover(definition.source.path, definition.statement))
        used = {node.id for node in ast.walk(definition.statement) if isinstance(node, ast.Name)}
        spans.update(_cover(definition.source.path, statement) for statement, pairs in definition.source.imports
                     if any(bound in used for _, bound in pairs))
        pending.extend(edges[name] & relevant - seen)
    return spans | request_path_spans(sources, roots)
