from __future__ import annotations

import ast
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from enum import StrEnum


class Source(StrEnum):
    QUERY = "query"
    FORM = "form"
    RAW_QUERY = "raw-query"
    RAW_FORM = "raw-form"


@dataclass(frozen=True, slots=True)
class FixedRead:
    source: Source
    name: str
    line: int


def _walk_local(nodes: Iterable[ast.AST]) -> Iterator[ast.AST]:
    for node in nodes:
        yield node
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            yield from _walk_local(ast.iter_child_nodes(node))


@dataclass(frozen=True, slots=True)
class Bindings:
    requests: set[str]
    aliases: dict[str, Source]
    parsers: frozenset[str]
    builtin_dict: bool


def _mapping(node: ast.expr, scope: Bindings) -> Source | None:
    match node:
        case ast.Attribute(value=ast.Name(id=name), attr="query_params") if name in scope.requests:
            return Source.QUERY
        case ast.Await(value=ast.Call(func=ast.Attribute(value=ast.Name(id=name), attr="form"))) if name in scope.requests:
            return Source.FORM
        case ast.Await(value=ast.Call(func=ast.Attribute(value=ast.Name(id=name), attr="body"))) if name in scope.requests:
            return Source.RAW_FORM
        case ast.Subscript(value=ast.Attribute(value=ast.Name(id=name), attr="scope"), slice=ast.Constant(value="query_string")) if name in scope.requests:
            return Source.RAW_QUERY
        case ast.Call(func=ast.Attribute(value=base, attr="decode")):
            origin = _mapping(base, scope)
            return origin if origin in {Source.RAW_QUERY, Source.RAW_FORM} else None
        case ast.Call(func=ast.Name(id="dict"), args=[argument], keywords=[]) if scope.builtin_dict:
            origin = _mapping(argument, scope)
            return origin if origin in {Source.QUERY, Source.FORM} else None
        case ast.Call(func=fn, args=[argument, *_]) if ast.unparse(fn) in scope.parsers:
            match _mapping(argument, scope):
                case Source.RAW_QUERY:
                    return Source.QUERY
                case Source.RAW_FORM:
                    return Source.FORM
                case _:
                    return None
        case ast.Name(id=name):
            return scope.aliases.get(name)
        case _:
            return None


def _parameters(function: ast.FunctionDef | ast.AsyncFunctionDef) -> tuple[ast.arg, ...]:
    args = function.args
    return (*args.posonlyargs, *args.args, *args.kwonlyargs)


def _query_parsers(tree: ast.Module, blocked: set[str]) -> frozenset[str]:
    declared: dict[str, list[str]] = {}
    for node in tree.body:
        match node:
            case ast.ImportFrom(module="urllib.parse", level=0, names=names):
                for item in names:
                    bound = item.asname or item.name
                    declared.setdefault(bound, []).append(bound if item.name == "parse_qs" else "")
            case ast.Import(names=names):
                for item in names:
                    bound = item.asname or item.name.partition(".")[0]
                    name = f"{item.asname or item.name}.parse_qs" if item.name == "urllib.parse" else ""
                    declared.setdefault(bound, []).append(name)
            case ast.ImportFrom(names=names):
                for item in names:
                    if item.name == "*":
                        return frozenset()
                    declared.setdefault(item.asname or item.name, []).append("")
    return frozenset(paths[0] for name, paths in declared.items()
                     if name not in blocked and len(paths) == 1 and paths[0])


def _bound_names(nodes: Iterable[ast.AST]) -> set[str]:
    names: set[str] = set()
    for node in _walk_local(nodes):
        match node:
            case ast.Name(id=name, ctx=ast.Store() | ast.Del()):
                names.add(name)
            case ast.FunctionDef(name=name) | ast.AsyncFunctionDef(name=name) | ast.ClassDef(name=name):
                names.add(name)
            case ast.Import(names=imports) | ast.ImportFrom(names=imports):
                names.update(alias.asname or alias.name.partition(".")[0] for alias in imports)
            case ast.ExceptHandler(name=str(name)) | ast.MatchAs(name=str(name)) | ast.MatchStar(name=str(name)):
                names.add(name)
            case _:
                continue
    return names


def _direct_helper_arguments(call: ast.Call, helper: ast.FunctionDef) -> list[tuple[str, ast.expr]]:
    positional = (*helper.args.posonlyargs, *helper.args.args)
    if len(call.args) > len(positional) or any(isinstance(arg, ast.Starred) for arg in call.args):
        return []
    keywords = {arg.arg for arg in (*helper.args.args, *helper.args.kwonlyargs)}
    supplied = [(parameter.arg, value) for parameter, value in zip(positional, call.args, strict=False)]
    for keyword in call.keywords:
        if keyword.arg not in keywords or keyword.arg is None:
            return []
        supplied.append((keyword.arg, keyword.value))
    names = {name for name, _ in supplied}
    required = {arg.arg for arg in positional[: len(positional) - len(helper.args.defaults)]}
    required.update(arg.arg for arg, default in zip(helper.args.kwonlyargs, helper.args.kw_defaults, strict=True)
                    if default is None)
    return supplied if len(names) == len(supplied) and required <= names else []


def fixed_reads(tree: ast.Module, handler: str) -> tuple[FixedRead, ...]:
    """Record fixed reads through native request mappings, including local helper parameters."""
    request_types = {alias.asname or alias.name for stmt in tree.body if isinstance(stmt, ast.ImportFrom)
                     and stmt.level == 0 and stmt.module in {"fastapi", "starlette.requests"}
                     for alias in stmt.names if alias.name == "Request"}
    matches = [stmt for stmt in tree.body
               if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)) and stmt.name == handler]
    if len(matches) != 1:
        return ()
    function = matches[0]
    declarations = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]
    counts = Counter(node.name for node in declarations)
    bound = _bound_names(node for node in tree.body if node not in declarations)
    module_rebounds = _bound_names(node for node in tree.body if not isinstance(node, (ast.Import, ast.ImportFrom)))
    parsers = _query_parsers(tree, module_rebounds)
    helpers = {node.name: node for node in declarations if isinstance(node, ast.FunctionDef)
               and not node.decorator_list and counts[node.name] == 1 and node.name not in bound}
    active: set[str] = set()
    reads: list[FixedRead] = []

    def scan(current: ast.FunctionDef | ast.AsyncFunctionDef, requests: set[str], aliases: dict[str, Source]) -> None:
        if current.name in active:
            return
        active.add(current.name)
        scan_body(current, requests, aliases)
        active.remove(current.name)

    def scan_body(current: ast.FunctionDef | ast.AsyncFunctionDef, requests: set[str], aliases: dict[str, Source]) -> None:
        stores = Counter(node.id for node in ast.walk(current) if isinstance(node, ast.Name)
                         and isinstance(node.ctx, (ast.Store, ast.Del)))
        locals_ = _bound_names(current.body)
        local_helpers = locals_ | {arg.arg for arg in ast.walk(current.args) if isinstance(arg, ast.arg)}
        scope = Bindings(requests, aliases, frozenset(parser for parser in parsers
                                                      if parser.partition(".")[0] not in local_helpers),
                         "dict" not in (bound | counts.keys() | local_helpers))
        for statement in current.body:
            for node in _walk_local([statement]):
                match node:
                    case ast.Subscript(value=mapping, slice=ast.Constant(value=str(key)), ctx=ast.Load()):
                        source = _mapping(mapping, scope)
                    case ast.Call(func=ast.Attribute(value=mapping, attr="get" | "getlist"), args=[ast.Constant(value=str(key)), *_]):
                        source = _mapping(mapping, scope)
                    case ast.Call(func=ast.Name(id=name)) if name in helpers and name not in local_helpers:
                        helper = helpers[name]
                        arguments = _direct_helper_arguments(node, helper)
                        rebound = _bound_names(helper.body)
                        forwarded = {param: source for param, value in arguments if param not in rebound
                                     and (source := _mapping(value, scope)) is not None}
                        request_params = {param for param, value in arguments if param not in rebound
                                          and isinstance(value, ast.Name) and value.id in requests}
                        if forwarded or request_params:
                            scan(helper, request_params, forwarded)
                        continue
                    case _:
                        continue
                if source is Source.QUERY or source is Source.FORM:
                    reads.append(FixedRead(source, key, node.lineno))
            match statement:
                case ast.Assign(targets=[ast.Name(id=name)], value=value) if stores[name] == 1:
                    source = _mapping(value, scope)
                    if source is not None:
                        aliases[name] = source
                case ast.Return() | ast.Raise():
                    break

    rebound = _bound_names(function.body)
    requests = {arg.arg for arg in _parameters(function) if isinstance(arg.annotation, ast.Name)
                and arg.annotation.id in request_types and arg.arg not in rebound}
    scan(function, requests, {})
    return tuple(dict.fromkeys(reads))
