"""Find source evidence for coroutine request paths without executing submissions."""

from __future__ import annotations

import ast
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import PurePosixPath

from judge_evidence import Span

type Function = ast.FunctionDef | ast.AsyncFunctionDef

_ROUTE_METHODS = frozenset({"get", "post", "put", "delete", "patch", "head", "options", "trace", "api_route", "route"})
_DEPENDENCIES = frozenset({"fastapi.Depends", "fastapi.Security", "fastapi.params.Depends", "fastapi.params.Security"})


@dataclass(frozen=True, slots=True)
class Source:
    path: PurePosixPath
    tree: ast.Module
    imports: tuple[tuple[ast.stmt, tuple[tuple[str, str], ...]], ...]


def _dotted(node: ast.AST) -> str:
    match node:
        case ast.Name(id=name):
            return name
        case ast.Attribute(value=base, attr=attr):
            prefix = _dotted(base)
            return f"{prefix}.{attr}" if prefix else ""
        case _:
            return ""


def _qualified(node: ast.AST, module: str, bindings: Mapping[str, str]) -> str:
    name = _dotted(node)
    head, dot, rest = name.partition(".")
    if not head:
        return ""
    return bindings.get(head, f"{module}.{head}" if module else head) + dot + rest


def _cover(path: PurePosixPath, node: ast.stmt) -> Span:
    decorators = getattr(node, "decorator_list", ())
    first = min((d.lineno for d in decorators), default=node.lineno)
    return Span(path, first, node.end_lineno or node.lineno)


def _callable_index(sources: Mapping[str, Source]) -> dict[str, tuple[str, Function]]:
    choices: dict[str, tuple[str, Function]] = {}
    for module, source in sources.items():
        for node in source.tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                choices[f"{module}.{node.name}"] = module, node
            if isinstance(node, ast.ClassDef):
                for member in node.body:
                    if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        choices[f"{module}.{node.name}.{member.name}"] = module, member
    return choices


def _callback_names(call: ast.Call, module: str, bindings: Mapping[str, str]) -> Sequence[ast.AST]:
    qual = _qualified(call.func, module, bindings)
    if qual in _DEPENDENCIES or qual in {"starlette.concurrency.run_in_threadpool", "anyio.to_thread.run_sync"}:
        return (*call.args[:1], *(kw.value for kw in call.keywords if kw.arg in {"dependency", "func"}))
    if isinstance(call.func, ast.Attribute) and call.func.attr in {"add_api_route", "add_route"}:
        return (*call.args[1:2], *(kw.value for kw in call.keywords if kw.arg == "endpoint"))
    return ()


def call_path_spans(sources: Mapping[str, Source]) -> set[Span]:
    index = _callable_index(sources)
    bindings = {module: {bound: full for _, pairs in source.imports for full, bound in pairs}
                for module, source in sources.items()}
    roots = set()
    for name, (module, function) in index.items():
        if isinstance(function, ast.AsyncFunctionDef) and any(
            isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr in _ROUTE_METHODS
            for d in function.decorator_list
        ):
            roots.add(name)
        for node in ast.walk(function.args):
            if isinstance(node, ast.Call):
                roots.update(qual for arg in _callback_names(node, module, bindings[module])
                             if (qual := _qualified(arg, module, bindings[module])) in index
                             and isinstance(index[qual][1], ast.AsyncFunctionDef))
    spans: set[Span] = set()
    for module, source in sources.items():
        for line in source.tree.body:
            if isinstance(line, ast.Expr) and isinstance(line.value, ast.Call):
                for arg in _callback_names(line.value, module, bindings[module]):
                    qual = _qualified(arg, module, bindings[module])
                    if qual in index and isinstance(index[qual][1], ast.AsyncFunctionDef):
                        roots.add(qual)
                        spans.add(_cover(source.path, line))

    pending = [(name, True) for name in roots]
    seen: set[tuple[str, bool]] = set()
    while pending:
        name, follow = pending.pop()
        if (name, follow) in seen:
            continue
        seen.add((name, follow))
        module, function = index[name]
        source = sources[module]
        spans.add(_cover(source.path, function))
        nodes = tuple(ast.walk(function))
        used = {node.id for node in nodes if isinstance(node, ast.Name)}
        spans.update(_cover(source.path, statement) for statement, pairs in source.imports
                     if any(bound in used for _, bound in pairs))
        if not follow:
            continue
        aliases = dict(bindings[module])
        for statement in function.body:
            match statement:
                case ast.Assign(targets=[ast.Name(id=receiver)], value=ast.Call(func=factory)):
                    target = _qualified(factory, module, aliases)
                    if any(key.startswith(f"{target}.") for key in index):
                        aliases[receiver] = target
                case _:
                    continue
        for node in nodes:
            if not isinstance(node, ast.Call):
                continue
            target = _qualified(node.func, module, aliases)
            if target in index:
                pending.append((target, True))
            for operand in _callback_names(node, module, aliases):
                callback = _qualified(operand, module, aliases)
                if callback in index:
                    pending.append((callback, isinstance(index[callback][1], ast.AsyncFunctionDef)))
    return spans
