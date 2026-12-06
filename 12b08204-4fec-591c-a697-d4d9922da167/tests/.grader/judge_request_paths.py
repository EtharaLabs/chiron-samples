from __future__ import annotations

import ast
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping, Set
from dataclasses import dataclass
from typing import Final, Literal

from judge_call_paths import Function, Source, _cover, _qualified
from judge_evidence import Span

_REQUEST_TYPES: Final = frozenset({"fastapi.Request", "starlette.requests.Request"})
_BOUNDARY_FIELDS: Final = frozenset({"session", "cookies", "headers", "query_params", "query_string"})
_DEPENDENCIES: Final = frozenset({
    "fastapi.Depends", "fastapi.params.Depends", "fastapi.param_functions.Depends",
    "fastapi.Security", "fastapi.params.Security", "fastapi.param_functions.Security",
})
_FIELDS: Final = frozenset({"fastapi.Form", "fastapi.Query", "fastapi.params.Form", "fastapi.params.Query",
                           "fastapi.param_functions.Form", "fastapi.param_functions.Query"})
type Origin = Literal["request", "mapping"]


@dataclass(frozen=True, slots=True)
class Site:
    source: Source
    module: str
    function: Function
    owner: ast.ClassDef | None = None


@dataclass(frozen=True, slots=True)
class Context:
    origins: Mapping[str, Origin]
    instances: Mapping[str, str]


def _sites(sources: Mapping[str, Source]) -> Iterator[tuple[str, Site]]:
    for module, source in sources.items():
        for node in source.tree.body:
            match node:
                case ast.FunctionDef() | ast.AsyncFunctionDef():
                    yield f"{module}.{node.name}", Site(source, module, node)
                case ast.ClassDef():
                    for member in node.body:
                        if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            yield f"{module}.{node.name}.{member.name}", Site(source, module, member, node)


def _parameters(arguments: ast.arguments) -> tuple[ast.arg, ...]:
    return (*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs)


def _body_nodes(statements: Iterable[ast.AST]) -> Iterator[ast.AST]:
    for node in statements:
        yield node
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            yield from _body_nodes(ast.iter_child_nodes(node))


def _origin(node: ast.AST, names: Mapping[str, Origin]) -> Origin | None:
    match node:
        case ast.Name(id=name):
            return names.get(name)
        case ast.Attribute(value=ast.Name(id=name), attr=field) if field in _BOUNDARY_FIELDS:
            return "mapping" if names.get(name) == "request" else None
        case ast.Subscript(value=ast.Attribute(value=ast.Name(id=name), attr="scope"),
                           slice=ast.Constant(value="query_string")):
            return "mapping" if names.get(name) == "request" else None
        case ast.Call(func=ast.Name(id="getattr"), args=[ast.Name(id=name), ast.Constant(value=str(field))], keywords=[]) if field in _BOUNDARY_FIELDS:
            return "mapping" if names.get(name) == "request" else None
        case ast.Call(func=ast.Name(id="dict"), args=[value], keywords=[]):
            return "mapping" if _origin(value, names) == "mapping" else None
        case ast.Call(func=ast.Attribute(value=ast.Name(id=name), attr="form")):
            return "mapping" if names.get(name) == "request" else None
        case ast.Await(value=value):
            return _origin(value, names)
        case _:
            return None


def _requests(site: Site, bindings: Mapping[str, str]) -> dict[str, Origin]:
    return {arg.arg: "request" for arg in _parameters(site.function.args) if arg.annotation is not None
            and any(_qualified(part, site.module, bindings) in _REQUEST_TYPES
                    for part in ast.walk(arg.annotation))}


def _known_context(site: Site, bindings: Mapping[str, str], forwarded: Mapping[str, Origin]) -> Context:
    stored = Counter(node.id for node in _body_nodes(site.function.body)
                     if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)))
    origins = {name: origin for name, origin in (_requests(site, bindings) | forwarded).items() if not stored[name]}
    positional = (*site.function.args.posonlyargs, *site.function.args.args)
    instances: dict[str, str] = {}
    if site.owner is not None and positional and not stored[positional[0].arg]:
        instances[positional[0].arg] = f"{site.module}.{site.owner.name}"
    for statement in site.function.body:
        match statement:
            case (ast.Assign(targets=[ast.Name(id=name)], value=value) |
                  ast.AnnAssign(target=ast.Name(id=name), value=ast.expr() as value)) if stored[name] == 1:
                if (origin := _origin(value, origins)) is not None:
                    origins[name] = origin
                if isinstance(value, ast.Call) and (factory := _qualified(value.func, site.module, bindings)):
                    instances[name] = factory
    return Context(origins, instances)


def _bound_target(node: ast.expr, site: Site, bindings: Mapping[str, str]) -> str:
    match node:
        case ast.Attribute(value=ast.Call(func=constructor), attr=member):
            return f"{_qualified(constructor, site.module, bindings)}.{member}"
        case ast.Call(func=ast.Name(id="getattr"), args=[base, ast.Constant(value=str(member))], keywords=[]):
            return _bound_target(ast.Attribute(value=base, attr=member), site, bindings)
        case ast.Call(func=factory):
            return _qualified(factory, site.module, bindings)
        case _:
            return _qualified(node, site.module, bindings)


def _flows(call: ast.Call, target: Site, context: Context) -> dict[str, Origin]:
    args = target.function.args
    positional = (*args.posonlyargs, *args.args)
    static = any(isinstance(d, ast.Name) and d.id == "staticmethod" for d in target.function.decorator_list)
    if target.owner is not None and not static:
        positional = positional[1:]
    keywords = {arg.arg for arg in (*args.args, *args.kwonlyargs)}
    paired = [*zip((arg.arg for arg in positional), call.args, strict=False),
              *((kw.arg, kw.value) for kw in call.keywords if kw.arg in keywords and kw.arg is not None)]
    return {name: origin for name, value in paired if (origin := _origin(value, context.origins)) is not None}


def request_path_spans(sources: Mapping[str, Source], roots: Set[str]) -> set[Span]:
    sites = dict(_sites(sources))
    imports = {module: {bound: qualified for _, pairs in source.imports for qualified, bound in pairs}
               for module, source in sources.items()}
    dependencies: dict[str, set[str]] = {}
    boundary: set[str] = set()
    for name, site in sites.items():
        bindings = imports[site.module]
        requests = _requests(site, bindings)
        targets: set[str] = set()
        for part in ast.walk(site.function):
            if _origin(part, requests) == "mapping":
                boundary.add(name)
            if not isinstance(part, ast.Call):
                continue
            callee = _qualified(part.func, site.module, bindings)
            if callee in _FIELDS:
                boundary.add(name)
            if callee in _DEPENDENCIES:
                operands = (*part.args[:1], *(kw.value for kw in part.keywords if kw.arg == "dependency"))
                targets.update(_bound_target(operand, site, bindings) for operand in operands)
        dependencies[name] = targets & sites.keys()
    while parents := {name for name, targets in dependencies.items() if name not in boundary and targets & boundary}:
        boundary.update(parents)

    spans: set[Span] = set()
    pending: list[tuple[str, dict[str, Origin]]] = [(name, {}) for name in roots & sites.keys()]
    seen: dict[str, set[tuple[str, Origin]]] = {}
    while pending:
        name, forwarded = pending.pop()
        entry = forwarded.items()
        if name in seen and entry <= seen[name]:
            continue
        seen.setdefault(name, set()).update(entry)
        site = sites[name]
        bindings = imports[site.module]
        context = _known_context(site, bindings, forwarded)
        if name not in roots:
            spans.add(_cover(site.source.path, site.function))
            if site.owner is not None:
                owner = site.owner
                first = min((d.lineno for d in owner.decorator_list), default=owner.lineno)
                last = max(owner.lineno, _cover(site.source.path, owner.body[0]).first - 1)
                spans.add(Span(site.source.path, first, last))
            used = {part.id for part in ast.walk(site.function) if isinstance(part, ast.Name)}
            spans.update(_cover(site.source.path, stmt) for stmt, pairs in site.source.imports
                         if any(bound in used for _, bound in pairs))
        pending.extend((target, {}) for target in dependencies[name] & boundary)
        if not context.origins:
            continue
        scope = dict(bindings) | context.instances
        for part in _body_nodes(site.function.body):
            if isinstance(part, ast.Call) and (target := _bound_target(part.func, site, scope)) in sites:
                if values := _flows(part, sites[target], context):
                    pending.append((target, values))
    return spans
