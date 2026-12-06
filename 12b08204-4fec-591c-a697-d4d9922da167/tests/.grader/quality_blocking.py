from __future__ import annotations

import ast
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from packet import is_test, sources

_HTTP_METHODS: Final = ("request", "get", "post", "put", "patch", "delete", "head", "options")
_SYNC_CLIENTS: Final = frozenset({"requests.Session", "requests.sessions.Session", "httpx.Client", "httpx2.Client"})
_SYNC_IO: Final = frozenset({
    "builtins.open", "io.open", "os.open", "os.read", "os.write", "time.sleep",
    "urllib.request.urlopen",
    "socket.create_connection", "subprocess.run", "subprocess.call", "subprocess.check_call",
    "subprocess.check_output",
    *(f"{library}.{method}" for library in ("requests", "httpx", "httpx2")
      for method in _HTTP_METHODS),
    *(f"{client}.{method}" for client in _SYNC_CLIENTS for method in (*_HTTP_METHODS, "send")),
})
_DATABASE: Final = frozenset({"sqlite3.connect", "cassandra.cluster.Cluster.connect", "cassandra.cluster.Session.execute"})
_HTTP_ROUTES: Final = frozenset({"get", "post", "put", "delete", "patch", "head", "options", "trace", "api_route"})


@dataclass(frozen=True, slots=True, order=True)
class BlockingCall:
    line: int
    callable: str


@dataclass(frozen=True, slots=True)
class ClientBinding:
    after_line: int
    constructor: str


def _imports(body: Iterable[ast.stmt]) -> dict[str, str]:
    names = {"open": "builtins.open"}
    for node in body:
        match node:
            case ast.Import(names=aliases):
                for alias in aliases:
                    package = alias.name.partition(".")[0]
                    names[alias.asname or package] = alias.name if alias.asname else package
            case ast.ImportFrom(module=str(module), level=0, names=aliases):
                for alias in aliases:
                    if alias.name == "*":
                        names.clear()
                    else:
                        names[alias.asname or alias.name] = f"{module}.{alias.name}"
            case ast.ImportFrom(names=aliases):
                for alias in aliases:
                    names.pop(alias.asname or alias.name, None)
            case _:
                continue
    return names


def _local_nodes(node: ast.AST) -> Iterator[ast.AST]:
    yield node
    match node:
        case ast.FunctionDef() | ast.AsyncFunctionDef() | ast.ClassDef() | ast.Lambda():
            return
        case ast.If(test=ast.Constant(value=bool(flag)), body=body, orelse=other):
            yield from _body_nodes(body if flag else other)
        case _:
            for child in ast.iter_child_nodes(node):
                yield from _local_nodes(child)


def _body_nodes(body: Iterable[ast.stmt]) -> Iterator[ast.AST]:
    for statement in body:
        yield from _local_nodes(statement)
        if isinstance(statement, (ast.Return, ast.Raise, ast.Break, ast.Continue)):
            return


def _shadowed(nodes: Iterable[ast.AST]) -> set[str]:
    shadowed: set[str] = set()
    for node in nodes:
        match node:
            case ast.Name(id=name, ctx=ast.Store() | ast.Del()) | ast.arg(arg=name):
                shadowed.add(name)
            case ast.FunctionDef(name=name) | ast.AsyncFunctionDef(name=name) | ast.ClassDef(name=name):
                shadowed.add(name)
            case ast.ExceptHandler(name=str(name)) | ast.MatchAs(name=str(name)) | ast.MatchStar(name=str(name)):
                shadowed.add(name)
            case ast.Import(names=aliases) | ast.ImportFrom(names=aliases):
                shadowed.update(alias.asname or alias.name.partition(".")[0] for alias in aliases)
            case _:
                continue
    return shadowed


def _qualified(node: ast.expr, names: Mapping[str, str]) -> str | None:
    match node:
        case ast.Name(id=name):
            return names.get(name)
        case ast.Attribute(value=base, attr=attr):
            prefix = _qualified(base, names)
            return f"{prefix}.{attr}" if prefix else None
        case _:
            return None


def _client_bindings(handler: ast.FunctionDef | ast.AsyncFunctionDef, names: Mapping[str, str]) -> dict[str, ClientBinding]:
    stores = Counter(node.id for node in ast.walk(handler)
                     if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)))
    alternatives = _shadowed(node for node in ast.walk(handler) if not isinstance(node, ast.Name))
    clients: dict[str, ClientBinding] = {}
    for statement in handler.body:
        match statement:
            case ast.Assign(targets=[ast.Name(id=name)], value=ast.Call(func=factory)):
                constructor = _qualified(factory, names)
                if stores[name] == 1 and name not in alternatives and constructor in _SYNC_CLIENTS and constructor is not None:
                    clients[name] = ClientBinding(statement.end_lineno or statement.lineno, constructor)
            case _:
                continue
    return clients


def observed_sync_io(tree: ast.Module, async_name: str) -> tuple[BlockingCall, ...]:
    """Find known sync I/O in an async entry and its same-module synchronous callees."""
    roots = [node for node in tree.body if isinstance(node, ast.AsyncFunctionDef) and node.name == async_name]
    if len(roots) != 1:
        return ()
    imports = _imports(tree.body)
    module_shadow = _shadowed(
        node for statement in tree.body if not isinstance(statement, (ast.Import, ast.ImportFrom))
        for node in _local_nodes(statement)
    )
    for name in module_shadow:
        imports.pop(name, None)
    helpers = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef) and not node.decorator_list}
    conflicting_helpers = _shadowed(
        node for statement in tree.body if not isinstance(statement, ast.FunctionDef)
        for node in _local_nodes(statement)
    )
    helpers = {name: node for name, node in helpers.items() if name not in conflicting_helpers
               and sum(isinstance(item, ast.FunctionDef) and item.name == name for item in tree.body) == 1}
    visited: set[str] = set()
    found: set[BlockingCall] = set()
    pending: list[ast.FunctionDef | ast.AsyncFunctionDef] = [roots[0]]
    while pending:
        handler = pending.pop()
        if handler.name in visited:
            continue
        visited.add(handler.name)
        nodes = list(_body_nodes(handler.body))
        shadowed = _shadowed([*ast.walk(handler.args), *(node for stmt in handler.body for node in ast.walk(stmt))])
        names = {name: value for name, value in imports.items() if name not in shadowed}
        clients = _client_bindings(handler, names)
        for node in nodes:
            if isinstance(node, ast.Call):
                symbol = _qualified(node.func, names)
                match node.func:
                    case ast.Attribute(value=ast.Name(id=name), attr=method) if name in clients:
                        binding = clients[name]
                        if node.lineno > binding.after_line:
                            symbol = f"{binding.constructor}.{method}"
                if symbol in (_SYNC_IO | _DATABASE) and symbol is not None:
                    found.add(BlockingCall(node.lineno, symbol))
                if isinstance(node.func, ast.Name) and node.func.id in helpers and node.func.id not in shadowed:
                    pending.append(helpers[node.func.id])
    return tuple(sorted(found))


def route_violations(root: Path) -> list[dict[str, str | int]]:
    """Report only proven inline operations on locally declared native async routes."""
    result: list[dict[str, str | int]] = []
    for relative, path in sources(root):
        if is_test(relative) or path.is_symlink():
            continue
        try:
            tree = ast.parse(path.read_bytes(), filename=relative.as_posix())
        except SyntaxError:
            continue
        imports = _imports(tree.body)
        shadow = _shadowed(node for statement in tree.body
                           if not isinstance(statement, (ast.Import, ast.ImportFrom))
                           for node in _local_nodes(statement))
        bindings = {name: qual for name, qual in imports.items() if name not in shadow}
        counts = Counter(node.id for node in ast.walk(tree)
                         if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)))
        routers: set[str] = set()
        for statement in tree.body:
            match statement:
                case ast.Assign(targets=[ast.Name(id=name)], value=ast.Call(func=factory)):
                    if counts[name] == 1 and _qualified(factory, bindings) in {"fastapi.FastAPI", "fastapi.APIRouter", "fastapi.routing.APIRouter"}:
                        routers.add(name)
                case _:
                    continue
        for route in tree.body:
            if not isinstance(route, ast.AsyncFunctionDef) or len(route.decorator_list) != 1:
                continue
            match route.decorator_list[0]:
                case ast.Call(func=ast.Attribute(value=ast.Name(id=router), attr=verb)) if router in routers and verb in _HTTP_ROUTES:
                    pass
                case _:
                    continue
            for call in observed_sync_io(tree, route.name):
                result.append({"id": "Q03" if call.callable in _DATABASE else "Q12",
                               "path": relative.as_posix(), "line": call.line, "callable": call.callable})
    return result
