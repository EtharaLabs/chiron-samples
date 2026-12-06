import ast
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Final

HTTP_METHODS: Final = frozenset({"get", "post", "put", "patch", "delete", "head", "options", "open", "request"})
TEST_ROOT: Final = PurePosixPath("argus/backend/tests")
TARGET_WIDTH: Final = 100
HEADING: Final = "### STATE A EVIDENCE: test-client requests"
PREAMBLE: Final = (
    "The verifier wrote this section from the State A test suite alone; nothing in it comes from the submission.",
    "Each entry names a State A test or fixture that sent an HTTP request to a route through the test client,",
    "followed by every such request it sent. A State A test that is not listed here sent no request that way.",
)

type Function = ast.FunctionDef | ast.AsyncFunctionDef


@dataclass(frozen=True, slots=True)
class Sender:
    kind: str
    node_id: str
    requests: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Helper:
    params: tuple[str, ...]
    client_params: frozenset[str]
    sends: tuple[tuple[str, str, ast.expr | None], ...]


def _is_fixture(node: Function) -> bool:
    for decorator in node.decorator_list:
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        if isinstance(target, ast.Name) and target.id == "fixture":
            return True
        if isinstance(target, ast.Attribute) and target.attr == "fixture":
            return True
    return False


def _params(node: Function) -> tuple[str, ...]:
    arguments = (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs)
    return tuple(argument.arg for argument in arguments if argument.arg not in {"self", "cls"})


def _makes_client(value: ast.expr | None) -> bool:
    if not isinstance(value, ast.Call):
        return False
    match value.func:
        case ast.Attribute(attr="test_client") | ast.Name(id="TestClient") | ast.Attribute(attr="TestClient"):
            return True
    return False


def _local_clients(node: Function, inherited: frozenset[str]) -> frozenset[str]:
    names = set(inherited)
    changed = True
    while changed:
        changed = False
        for part in ast.walk(node):
            bound: list[tuple[ast.expr, ast.expr | None]] = []
            match part:
                case ast.Assign(targets=targets, value=value):
                    bound.extend((target, value) for target in targets)
                case ast.With() | ast.AsyncWith():
                    bound.extend((item.optional_vars, item.context_expr) for item in part.items
                                 if item.optional_vars is not None)
            for target, value in bound:
                if not isinstance(target, ast.Name) or target.id in names:
                    continue
                if _makes_client(value) or (isinstance(value, ast.Name) and value.id in names):
                    names.add(target.id)
                    changed = True
    return frozenset(names)


def _keyword(call: ast.Call, names: frozenset[str]) -> ast.expr | None:
    return next((keyword.value for keyword in call.keywords if keyword.arg in names), None)


def _request(call: ast.Call, method: str) -> tuple[str, ast.expr | None]:
    """Method label and target; open() and request() name the method in an argument."""
    match method:
        case "request":
            label = ast.unparse(call.args[0]) if call.args else _render(_keyword(call, frozenset({"method"})))
            target = call.args[1] if len(call.args) > 1 else _keyword(call, frozenset({"url", "path"}))
            return f"REQUEST({label})", target
        case "open":
            given = _keyword(call, frozenset({"method"}))
            label = "GET" if given is None else f"OPEN({ast.unparse(given)})"
            target = call.args[0] if call.args else _keyword(call, frozenset({"path", "url"}))
            return label, target
        case _:
            target = call.args[0] if call.args else _keyword(call, frozenset({"path", "url"}))
            return method.upper(), target


def _render(expr: ast.expr | None) -> str:
    if expr is None:
        return "<no path>"
    text = ast.unparse(expr)
    return text if len(text) <= TARGET_WIDTH else text[: TARGET_WIDTH - 3] + "..."


def _bind(helper: Helper, call: ast.Call) -> dict[str, ast.expr]:
    bound = dict(zip(helper.params, call.args, strict=False))
    bound.update((keyword.arg, keyword.value) for keyword in call.keywords if keyword.arg is not None)
    return bound


def _substitute(expr: ast.expr | None, bound: Mapping[str, ast.expr]) -> ast.expr | None:
    if isinstance(expr, ast.Name) and expr.id in bound:
        return bound[expr.id]
    return expr


def _sends(node: Function, clients: frozenset[str], helpers: Mapping[str, Helper]) -> Iterator[tuple[str, str, ast.expr | None]]:
    for part in ast.walk(node):
        if not isinstance(part, ast.Call):
            continue
        match part.func:
            case ast.Attribute(value=ast.Name(id=name), attr=method) if name in clients and method in HTTP_METHODS:
                yield name, *_request(part, method)
            case ast.Name(id=name) if name in helpers:
                helper = helpers[name]
                bound = _bind(helper, part)
                passed = {param for param in helper.client_params
                          if isinstance(bound.get(param), ast.Name) and bound[param].id in clients}
                for param, method, target in helper.sends:
                    if param in passed:
                        argument = bound[param]
                        assert isinstance(argument, ast.Name)
                        yield argument.id, method, _substitute(target, bound)


@dataclass(frozen=True, slots=True)
class _Module:
    path: PurePosixPath
    tree: ast.Module


def _modules(files: Mapping[str, str]) -> list[_Module]:
    return [_Module(PurePosixPath(path), ast.parse(text, filename=path))
            for path, text in sorted(files.items())
            if PurePosixPath(path).is_relative_to(TEST_ROOT) and path.endswith(".py")]


def _module_name(path: PurePosixPath) -> str:
    return ".".join(path.with_suffix("").parts)


def _helpers(modules: list[_Module]) -> dict[str, dict[str, Helper]]:
    local: dict[str, dict[str, Helper]] = {}
    for module in modules:
        found: dict[str, Helper] = {}
        for node in module.tree.body:
            if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                continue
            if node.name.startswith("test_") or _is_fixture(node):
                continue
            params = _params(node)
            sends = tuple((name, method, target) for name, method, target in _sends(node, frozenset(params), {}))
            if sends:
                found[node.name] = Helper(params, frozenset(name for name, _, _ in sends), sends)
        local[_module_name(module.path)] = found
    visible: dict[str, dict[str, Helper]] = {}
    for module in modules:
        name = _module_name(module.path)
        helpers = dict(local[name])
        for node in module.tree.body:
            if isinstance(node, ast.ImportFrom) and node.module in local:
                for alias in node.names:
                    if alias.name in local[node.module]:
                        helpers[alias.asname or alias.name] = local[node.module][alias.name]
        visible[name] = helpers
    return visible


def _fixtures(module: _Module) -> dict[str, Function]:
    return {node.name: node for node in module.tree.body
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and _is_fixture(node)}


def _scopes(modules: list[_Module]) -> dict[PurePosixPath, list[_Module]]:
    """Fixture modules visible to each module: its ancestor conftests, nearest last, then itself."""
    conftests = {module.path.parent: module for module in modules if module.path.name == "conftest.py"}
    scopes: dict[PurePosixPath, list[_Module]] = {}
    for module in modules:
        chain = [conftests[parent] for parent in reversed(module.path.parents) if parent in conftests]
        if module.path.name != "conftest.py":
            chain.append(module)
        scopes[module.path] = chain
    return scopes


def _client_fixtures(modules: list[_Module], scopes: Mapping[PurePosixPath, list[_Module]]) -> dict[PurePosixPath, frozenset[str]]:
    clients: dict[PurePosixPath, set[str]] = {module.path: set() for module in modules}
    changed = True
    while changed:
        changed = False
        for module in modules:
            for source in scopes[module.path]:
                for name, fixture in _fixtures(source).items():
                    if name in clients[module.path]:
                        continue
                    visible = frozenset(clients[source.path] | clients[module.path])
                    params = frozenset(_params(fixture)) & visible
                    local = _local_clients(fixture, params)
                    for part in ast.walk(fixture):
                        value = part.value if isinstance(part, ast.Return | ast.Yield) else None
                        if _makes_client(value) or (isinstance(value, ast.Name) and value.id in local):
                            clients[module.path].add(name)
                            changed = True
                            break
    return {path: frozenset(names) for path, names in clients.items()}


def _entries(module: _Module) -> Iterator[tuple[str, Function]]:
    for node in module.tree.body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            if node.name.startswith("test_"):
                yield f"{module.path}::{node.name}", node
            elif _is_fixture(node):
                yield f"fixture {module.path}::{node.name}", node
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            for method in node.body:
                if isinstance(method, ast.FunctionDef | ast.AsyncFunctionDef) and method.name.startswith("test_"):
                    yield f"{module.path}::{node.name}::{method.name}", method


def request_index(files: Mapping[str, str]) -> tuple[Sender, ...]:
    modules = _modules(files)
    helpers = _helpers(modules)
    clients = _client_fixtures(modules, _scopes(modules))
    senders: list[Sender] = []
    for module in modules:
        visible = clients[module.path]
        for node_id, node in _entries(module):
            local = _local_clients(node, frozenset(_params(node)) & visible)
            requests: list[str] = []
            for _, method, target in _sends(node, local, helpers[_module_name(module.path)]):
                request = f"{method} {_render(target)}"
                if request not in requests:
                    requests.append(request)
            if requests:
                kind = "fixture" if node_id.startswith("fixture ") else "test"
                senders.append(Sender(kind, node_id.removeprefix("fixture "), tuple(requests)))
    return tuple(senders)


def render_section(senders: tuple[Sender, ...]) -> str:
    lines = [HEADING, *PREAMBLE]
    lines.extend(f"{sender.kind} {sender.node_id}: {'; '.join(sender.requests)}" for sender in senders)
    return "\n".join(lines) + "\n"
