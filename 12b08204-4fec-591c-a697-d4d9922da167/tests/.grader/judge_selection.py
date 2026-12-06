from __future__ import annotations

import ast
import io
import json
import tokenize
from collections.abc import Iterator
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from typing import Final

from judge_call_paths import Source, call_path_spans
from judge_evidence import REWARDKIT_FILE_BYTES, EvidenceError, PacketTransportLimit, Span, physical_lines, render
from judge_quality_paths import quality_path_spans
from packet import SURFACE, defines_surface, is_test, module_name, sources
from statea_requests import render_section, request_index

_FRAMEWORK: Final = frozenset({"fastapi", "starlette", "flask", "werkzeug", "asgiref", "a2wsgi", "uvicorn", "gunicorn"})
_STRUCTURE: Final = frozenset({
    "FastAPI", "APIRouter", "Depends", "Security", "include_router", "mount", "add_api_route",
    "add_middleware", "WSGIMiddleware", "WSGIMiddlewareAdapter", "WSGIToASGI",
    "getattr", "import_module", "__import__",
})
_ACCESS: Final = frozenset({
    "session", "cookies", "headers", "authorization", "is_authenticated", "is_anonymous",
    "has_role", "has_roles", "roles", "role", "current_user", "login_required", "require_roles",
})
_ERRORS: Final = frozenset({"exception_handler", "add_exception_handler", "HTTPException",
                           "error_handler", "trace_id", "traceback", "error_response"})
_CLIENT: Final = frozenset({"TestClient", "AsyncClient", "ASGITransport", "FlaskClient", "test_client",
                           "flask_client", "get_json", "follow_redirects", "cookie_jar"})
_SCOPES: Final = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
STATE_A_SECTION_SHA256: Final = "a24d4066661f1251da34a69ff18513cc331b3cc85cd71fabc196189d9e9977ca"


@dataclass(frozen=True, slots=True)
class Module:
    path: Path
    text: str
    tree: ast.Module


@dataclass(frozen=True, slots=True)
class PacketReceipt:
    characters: int
    sha256: str


def _test_code_spans(path: PurePosixPath, text: str) -> Iterator[Span]:
    lines = physical_lines(text)
    standalone = {token.start[0] for token in tokenize.generate_tokens(io.StringIO(text).readline)
                  if token.type == tokenize.COMMENT and not token.line[:token.start[1]].strip()}
    start = 1
    for stop in sorted(standalone | {len(lines) + 1}):
        if stop > start:
            yield Span(path, start, stop - 1)
        start = stop + 1


def _syntax(node: ast.AST) -> Iterator[ast.AST]:
    yield node
    for child in ast.iter_child_nodes(node):
        if not isinstance(child, (ast.stmt, ast.ExceptHandler, ast.match_case)):
            yield from _syntax(child)


def _terms(statement: ast.AST) -> set[str]:
    result: set[str] = set()
    for node in _syntax(statement):
        match node:
            case ast.Name(id=name) | ast.Attribute(attr=name) | ast.Constant(value=str(name)):
                result.add(name.casefold())
            case _:
                continue
    return result


def _imports(node: ast.stmt, current: Path) -> list[tuple[str, str]]:
    match node:
        case ast.Import(names=names):
            return [(alias.name, alias.asname or alias.name.partition(".")[0]) for alias in names]
        case ast.ImportFrom(module=module, level=level, names=names):
            package = module_name(current).split(".")
            if current.name != "__init__.py":
                package = package[:-1]
            base = package[:len(package) - level + 1] if level else []
            prefix = ".".join([*base, *([module] if module else [])])
            return [(f"{prefix}.{alias.name}".lstrip("."), alias.asname or alias.name) for alias in names]
        case _:
            return []


def _header(node: ast.stmt) -> tuple[int, int]:
    issues = getattr(node, "decorator_list", ())
    first = min((item.lineno for item in issues), default=node.lineno)
    body = getattr(node, "body", None)
    if isinstance(body, list) and body and isinstance(body[0], ast.stmt):
        return first, max(node.lineno, body[0].lineno - 1)
    return first, node.end_lineno or node.lineno


def _pick(node: ast.AST, match_terms: set[str], lines: set[int]) -> bool:
    terms = _terms(node)
    if isinstance(node, _SCOPES):
        terms |= {node.name.casefold()}
    here = bool(terms & match_terms)
    children = [child for child in ast.iter_child_nodes(node)
                if isinstance(child, (ast.stmt, ast.ExceptHandler, ast.match_case))]
    relevant_child = False
    for child in children:
        if _pick(child, match_terms, lines):
            relevant_child = True
    if isinstance(node, ast.stmt) and (here or relevant_child):
        first, last = _header(node)
        if isinstance(node, _SCOPES) and node.name in SURFACE:
            last = node.end_lineno or last
        lines.update(range(first, last + 1))
    return here or relevant_child


def _selection(module: Module, compat: set[str], vocabulary: frozenset[str] | None = None) -> set[int]:
    path, tree = module.path, module.tree
    is_test_file = is_test(path)
    default = _CLIENT if is_test_file else _STRUCTURE | _ACCESS | _ERRORS | SURFACE
    terms = {word.casefold() for word in (default if vocabulary is None else vocabulary)}
    wrapper_bindings: set[str] = set()
    lines: set[int] = set()
    for statement in ast.walk(tree):
        if not isinstance(statement, ast.stmt):
            continue
        for imported, bound in _imports(statement, path):
            wrapper = any(imported == name or imported.startswith(f"{name}.") for name in compat)
            framework = imported.partition(".")[0] in _FRAMEWORK
            test_client = is_test_file and imported.split(".")[-1].casefold() in terms
            if wrapper or framework or test_client:
                lines.update(range(statement.lineno, (statement.end_lineno or statement.lineno) + 1))
                if wrapper:
                    wrapper_bindings.add(bound.casefold())
                elif test_client and imported.split(".")[-1] not in {"TestClient", "AsyncClient", "ASGITransport"}:
                    terms.add(bound.casefold())
    changed = True
    while changed:
        changed = False
        for statement in tree.body:
            match statement:
                case ast.Assign(targets=targets, value=value):
                    candidates = targets
                case ast.AnnAssign(target=target, value=ast.expr() as value):
                    candidates = [target]
                case _:
                    continue
            source = value.func if isinstance(value, ast.Call) else value
            if not isinstance(source, (ast.Name, ast.Attribute)) or not (_terms(source) & wrapper_bindings):
                continue
            for target in candidates:
                if isinstance(target, ast.Name) and target.id.casefold() not in wrapper_bindings:
                    wrapper_bindings.add(target.id.casefold())
                    changed = True
    terms.update(wrapper_bindings)
    for statement in tree.body:
        _pick(statement, terms, lines)
    return lines


def read_modules(root: Path) -> list[Module]:
    """Parse every snapshot source once, refusing anything that is not a regular file."""
    modules: list[Module] = []
    for relative, path in sources(root):
        if path.is_symlink() or path.resolve(strict=True) != path.absolute():
            raise EvidenceError(f"nonregular Python source in snapshot: {relative.as_posix()}")
        try:
            source = path.read_text(encoding="utf-8")
            modules.append(Module(relative, source, ast.parse(source, filename=relative.as_posix())))
        except (OSError, UnicodeError, SyntaxError) as exc:
            raise EvidenceError(f"cannot parse source for packet: {relative.as_posix()}") from exc
    return modules


def compat_modules(modules: list[Module]) -> set[str]:
    """Modules that define a Flask-era surface name, so a wrapper can be traced through them."""
    return {module_name(module.path) for module in modules
            if not is_test(module.path) and defines_surface(module.text)}


def application_sources(modules: list[Module]) -> dict[str, Source]:
    """The non-test modules in the shape the call-path and quality-path analyses consume."""
    return {
        module_name(module.path): Source(
            PurePosixPath(module.path.as_posix()), module.tree,
            tuple((node, tuple(bindings)) for node in module.tree.body
                  if (bindings := _imports(node, module.path))),
        )
        for module in modules if not is_test(module.path)
    }


def build_packet(root: Path) -> str:
    root = root.resolve(strict=True)
    modules = read_modules(root)
    compat = compat_modules(modules)
    spans: list[Span] = []
    compact: set[PurePosixPath] = set()
    for module in modules:
        path = PurePosixPath(module.path.as_posix())
        if module.path.parts[:3] in {("argus", "backend", "tests"), ("argus", "client", "tests")} or module.path.name == "conftest.py":
            spans.extend(_test_code_spans(path, module.text))
            compact.add(path)
        else:
            spans.extend(Span(path, line, line) for line in sorted(_selection(module, compat)))
    application = application_sources(modules)
    spans.extend(call_path_spans(application))
    spans.extend(quality_path_spans(application))
    large = {module.path.as_posix() for module in modules if len(physical_lines(module.text)) > 32}
    compact.update(span.path for span in spans if span.path.as_posix() in large)
    return render(root, spans, compact=compact)


def state_a_section(suite: Path) -> str:
    """The reviewed State A request evidence, rendered from the pinned State A suite alone."""
    try:
        files = json.loads(suite.read_text(encoding="utf-8"))["files"]
        section = render_section(request_index(files))
    except (OSError, UnicodeError, ValueError, KeyError, TypeError, SyntaxError) as exc:
        raise EvidenceError("cannot read the State A suite for the request evidence") from exc
    if sha256(section.encode("utf-8")).hexdigest() != STATE_A_SECTION_SHA256:
        raise EvidenceError("State A request evidence differs from its reviewed bytes")
    return section


def materialize_packet(root: Path, target: Path, state_a_suite: Path) -> PacketReceipt:
    """Publish only a complete, bounded packet into the verifier's private directory."""
    target.unlink(missing_ok=True)
    built = build_packet(root)
    text = built + ("" if built.endswith("\n") else "\n") + state_a_section(state_a_suite)
    data = text.encode("utf-8")
    if len(data) > REWARDKIT_FILE_BYTES:
        raise PacketTransportLimit(len(data))
    with TemporaryDirectory(dir=target.parent) as holding:
        pending = Path(holding) / target.name
        pending.write_bytes(data)
        pending.chmod(0o400)
        pending.replace(target)
    return PacketReceipt(len(text), sha256(data).hexdigest())
