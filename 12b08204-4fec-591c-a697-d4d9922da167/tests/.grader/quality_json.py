from __future__ import annotations

import ast
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

_SERIALIZERS: Final = frozenset({"json", "orjson", "ujson"})
_RESPONSE_MODULES: Final = frozenset({"fastapi", "fastapi.responses", "starlette.responses"})


@dataclass(frozen=True, slots=True)
class DirectSerialization:
    line: int
    serializer: str


@dataclass(frozen=True, slots=True)
class Serializers:
    imports: Mapping[str, str]
    direct_dump_helpers: Mapping[str, str]


def _imports(tree: ast.Module) -> dict[str, str]:
    aliases: dict[str, str] = {}
    for statement in tree.body:
        match statement:
            case ast.Import(names=names):
                for name in names:
                    if name.name in _SERIALIZERS:
                        aliases[name.asname or name.name] = name.name
                    else:
                        aliases.pop(name.asname or name.name.partition(".")[0], None)
            case ast.ImportFrom(module=module, level=0, names=names):
                for name in names:
                    if name.name == "*":
                        aliases.clear()
                    elif module in _SERIALIZERS and name.name == "dumps":
                        aliases[name.asname or name.name] = f"{module}.dumps"
                    elif module in _RESPONSE_MODULES and name.name == "Response":
                        aliases[name.asname or name.name] = "response"
                    else:
                        aliases.pop(name.asname or name.name, None)
            case _:
                continue
    return aliases


def _assigned(node: ast.AST) -> set[str]:
    names: set[str] = set()
    for child in ast.walk(node):
        match child:
            case ast.Name(id=name, ctx=ast.Store() | ast.Del()) | ast.arg(arg=name):
                names.add(name)
            case ast.FunctionDef(name=name) | ast.AsyncFunctionDef(name=name) | ast.ClassDef(name=name):
                names.add(name)
            case ast.ExceptHandler(name=str(name)) | ast.MatchAs(name=str(name)) | ast.MatchStar(name=str(name)):
                names.add(name)
            case _:
                continue
    return names


def _serializer(expr: ast.expr, symbols: Serializers, local: dict[str, str]) -> str | None:
    imports = symbols.imports
    match expr:
        case ast.Name(id=name):
            return local.get(name)
        case ast.IfExp(body=when_true, orelse=when_false):
            left = _serializer(when_true, symbols, local)
            right = _serializer(when_false, symbols, local)
            return left if left == right else None
        case ast.Call(func=ast.Attribute(value=ast.Name(id=name), attr="dumps")) if imports.get(name) in _SERIALIZERS:
            return f"{imports[name]}.dumps"
        case ast.Call(func=ast.Name(id=name), args=[argument], keywords=[]) if name in symbols.direct_dump_helpers and not isinstance(argument, ast.Starred):
            return symbols.direct_dump_helpers[name]
        case ast.Call(func=ast.Name(id=name)) if imports.get(name, "").endswith(".dumps"):
            return imports[name]
        case ast.Call(func=ast.Name(id=name), args=args, keywords=keywords) if imports.get(name) == "response":
            content = [kw.value for kw in keywords if kw.arg == "content"]
            media = [kw.value for kw in keywords if kw.arg == "media_type"]
            if not media and len(args) >= 4:
                media = [args[3]]
            match media:
                case [ast.Constant(value=str(value))] if value.partition(";")[0].strip().lower() == "application/json" or value.partition(";")[0].strip().lower().endswith("+json"):
                    if len(content) == 1 and not args:
                        return _serializer(content[0], symbols, local)
                    if args and not content:
                        return _serializer(args[0], symbols, local)
            return None
        case _:
            return None


def _plain_target(target: ast.expr, provenance: str | None, local: dict[str, str]) -> None:
    for name in _assigned(target):
        local.pop(name, None)
    if provenance is not None and isinstance(target, ast.Name):
        local[target.id] = provenance


def _direct_dump_helpers(tree: ast.Module, imports: dict[str, str]) -> dict[str, str]:
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            imported.update(alias.asname or alias.name.partition(".")[0] for alias in node.names)
    if "*" in imported:
        return {}

    result: dict[str, str] = {}
    direct = Serializers(imports, {})
    for statement in tree.body:
        match statement:
            case ast.FunctionDef(name=name, decorator_list=[], body=[ast.Return(value=ast.Call(args=[ast.Name(id=argument)], keywords=[]) as payload)]):
                args = statement.args
                positional = (*args.posonlyargs, *args.args)
                if (len(positional) != 1 or positional[0].arg != argument or args.defaults
                        or args.kwonlyargs or args.vararg or args.kwarg or name in imported):
                    continue
                if any(name in _assigned(other) for other in tree.body if other is not statement):
                    continue
                if (serializer := _serializer(payload, direct, {})) is not None:
                    result[name] = serializer
    return result


def direct_returns(tree: ast.Module, route: str) -> tuple[DirectSerialization, ...]:
    """Find confirmed local flows from a JSON serializer to a return; silence is not a pass."""
    handlers = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                 and node.name == route]
    if len(handlers) != 1:
        return ()
    handler = handlers[0]
    aliases = _imports(tree)
    rebound = _assigned(tree)
    for node in ast.walk(handler):
        match node:
            case ast.Import(names=names) | ast.ImportFrom(names=names):
                rebound.update(name.asname or name.name.partition(".")[0] for name in names)
            case _:
                continue
    for name in rebound:
        aliases.pop(name, None)
    symbols = Serializers(aliases, _direct_dump_helpers(tree, aliases))
    local: dict[str, str] = {}
    for statement in handler.body:
        match statement:
            case ast.Return(value=ast.expr() as value):
                serializer = _serializer(value, symbols, local)
                return (DirectSerialization(statement.lineno, serializer),) if serializer else ()
            case ast.Return() | ast.Raise():
                return ()
            case ast.Assign(targets=targets, value=value):
                provenance = _serializer(value, symbols, local)
                for target in targets:
                    _plain_target(target, provenance, local)
            case ast.AnnAssign(target=target, value=ast.expr() as value):
                _plain_target(target, _serializer(value, symbols, local), local)
            case _:
                for name in _assigned(statement):
                    local.pop(name, None)
    return ()
