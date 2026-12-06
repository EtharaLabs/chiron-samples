from __future__ import annotations

import ast
from dataclasses import dataclass
from typing import Final

from dispatch_grade import Context, Item, Operation

_OFFLOADERS: Final = frozenset({"anyio.to_thread.run_sync", "starlette.concurrency.run_in_threadpool"})
_TARGETS: Final = {
    "builtins.open": Item.OTHER_IO,
    "io.open": Item.OTHER_IO,
    "os.read": Item.OTHER_IO,
    "os.write": Item.OTHER_IO,
    "time.sleep": Item.OTHER_IO,
    "sqlite3.connect": Item.DATABASE,
}
_BOUND_TARGETS: Final = {
    "requests.sessions.Session.send": Item.OTHER_IO,
    "sqlite3.Connection.execute": Item.DATABASE,
}


@dataclass(frozen=True, slots=True)
class Alternative:
    key: str
    item: Item
    operation: Operation


@dataclass(frozen=True, slots=True)
class VerifiedMethod:
    """Independent provenance for the receiver type and method at this exact use."""

    expression: ast.Attribute
    receiver_type: str
    qualified_method: str


@dataclass(frozen=True, slots=True)
class VerifiedImport:
    """Independent import provenance, including absence of rebinding at this use."""

    expression: ast.Name | ast.Attribute
    qualified_name: str


def resolve_bound_call(
    expression: ast.expr, method: VerifiedMethod, offloader: VerifiedImport | None = None,
) -> Alternative | None:
    """Classify one proven dispatch site, not its arguments or the rest of its route."""
    item = _BOUND_TARGETS.get(method.qualified_method)
    if item is None or method.qualified_method != f"{method.receiver_type}.{method.expression.attr}":
        return None

    match expression:
        case ast.Call(func=target, args=arguments, keywords=keywords) if target is method.expression:
            context = Context.LOOP
        case ast.Await(value=ast.Call(func=helper, args=[first, *rest], keywords=outer_keywords)):
            if offloader is None or helper is not offloader.expression or offloader.qualified_name not in _OFFLOADERS:
                return None
            match first:
                case ast.Attribute() if first is method.expression:
                    context, arguments, keywords = Context.OFFLOADED, rest, outer_keywords
                case ast.Call(func=target, args=arguments, keywords=keywords) if target is method.expression:
                    context = Context.LOOP
                case _:
                    return None
        case _:
            return None

    if any(not isinstance(arg, (ast.Name, ast.Constant)) for arg in arguments):
        return None
    if any(kw.arg is None or not isinstance(kw.value, (ast.Name, ast.Constant)) for kw in keywords):
        return None
    return Alternative(f"{method.expression.lineno}:{method.expression.col_offset}", item,
                       Operation(method.qualified_method, context))


def _name(expr: ast.expr, imports: dict[str, str]) -> str | None:
    match expr:
        case ast.Name(id=name):
            return imports.get(name)
        case ast.Attribute(value=parent, attr=attr):
            base = _name(parent, imports)
            return f"{base}.{attr}" if base else None
        case _:
            return None


def _imports(statements: list[ast.stmt]) -> dict[str, str] | None:
    names: dict[str, str] = {}
    for statement in statements:
        match statement:
            case ast.Import(names=aliases):
                bindings = [(alias.asname or alias.name.split(".")[0],
                             alias.name if alias.asname else alias.name.split(".")[0]) for alias in aliases]
            case ast.ImportFrom(module=str(module), level=0, names=aliases):
                bindings = [(alias.asname or alias.name, f"{module}.{alias.name}") for alias in aliases]
            case _:
                return None
        for bound, qualified in bindings:
            if bound in names or bound == "*":
                return None
            names[bound] = qualified
    return names


def _invocation(
    value: ast.expr, imports: dict[str, str], admitted: frozenset[str],
) -> tuple[ast.Subscript, Context] | None:
    match value:
        case ast.Call(func=ast.Subscript() as selected):
            return selected, Context.LOOP
        case ast.Await(value=ast.Call(func=executor, args=[ast.Subscript() as selected, *_])):
            if _name(executor, imports) in admitted:
                return selected, Context.OFFLOADED
            return None
        case _:
            return None


def resolve_local_table(
    handler: ast.AsyncFunctionDef, verified_callables: frozenset[str],
) -> tuple[Alternative, ...] | None:
    """Resolve one terminal site, given independent import and binding provenance."""
    if len(handler.body) < 3 or handler.type_params:
        return None
    imports = _imports(handler.body[:-2])
    if not imports:
        return None
    match handler.body[-2:]:
        case [ast.Assign(targets=[ast.Name(id=table)], value=ast.Dict(keys=keys, values=targets)),
              ast.Return(value=ast.expr() as result)] if table not in imports and keys:
            invocation = _invocation(result, imports, verified_callables & _OFFLOADERS)
            if invocation is None:
                return None
            selected, context = invocation
        case _:
            return None

    match selected.value, selected.slice:
        case ast.Name(id=name), ast.Constant(value=str(key)) if name == table:
            literal_key = key
        case ast.Name(id=name), ast.Name(id=key) if name == table and key != table and key not in imports:
            if key not in {arg.arg for arg in [*handler.args.posonlyargs, *handler.args.args, *handler.args.kwonlyargs]}:
                return None
            literal_key = None
        case _:
            return None

    # Other argument expressions execute before the handoff and may have independent effects.
    call = result.value if isinstance(result, ast.Await) else result
    if not isinstance(call, ast.Call):
        return None
    arguments = call.args[1:] if context is Context.OFFLOADED else call.args
    if call.keywords or any(not isinstance(arg, (ast.Name, ast.Constant)) for arg in arguments):
        return None

    alternatives: dict[str, Alternative] = {}
    for key, target in zip(keys, targets, strict=True):
        match key:
            case ast.Constant(value=str(label)) if label not in alternatives:
                qualified = _name(target, imports)
                item = _TARGETS.get(qualified) if qualified is not None else None
                if item is None or qualified is None or qualified not in verified_callables:
                    return None
                alternatives[label] = Alternative(label, item, Operation(qualified, context))
            case _:
                return None
    if literal_key is not None:
        selected_alternative = alternatives.get(literal_key)
        return () if selected_alternative is None else (selected_alternative,)
    return tuple(alternatives.values())
