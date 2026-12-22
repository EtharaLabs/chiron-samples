"""Small pieces of routing vocabulary shared by every controller."""
from dataclasses import dataclass

from fastapi import APIRouter, Depends, Request
from starlette.routing import Match, Mount
from starlette.types import ASGIApp, Receive, Scope, Send

from argus.backend.urls import ENDPOINT_OVERRIDE, ROUTE_DISPATCHED

#: Methods a read-only route answers. ``HEAD`` is spelled out because FastAPI,
#: unlike plain Starlette, does not imply it from ``GET``.
READ_METHODS = ["GET", "HEAD"]

#: Methods the router never declares but the application has always answered.
IMPLICIT_METHODS = frozenset({"OPTIONS"})

_ROUTING_MATCH = "argus_routing_match"


@dataclass(frozen=True)
class RoutingMatch:
    """What the router will make of a request, worked out before it runs.

    ``methods`` is everything the matching routes accept, ``name`` the endpoint
    that would serve the request (or, when none would, the endpoint the path
    belongs to). ``opaque`` marks a path served by something that answers for
    itself and declares no methods, which is left entirely alone.
    """

    methods: frozenset[str] = frozenset()
    name: str | None = None
    opaque: bool = False
    #: ``methods`` plus whatever the application answers without declaring.
    allowed: frozenset[str] = frozenset()

    @property
    def served(self) -> bool:
        """Whether anything at all is served at this path."""
        return bool(self.methods) or self.opaque


def routing_match(scope: Scope) -> RoutingMatch:
    """Resolve ``scope`` against the application's routes, once per request.

    The endpoint is named here rather than after dispatch because an endpoint
    is not only what ran: authentication happens before the route is entered
    and its failures are reported in the terms of the endpoint asked for, the
    way the previous router named the rule it matched before running anything.
    """
    cached = scope.get(_ROUTING_MATCH)
    if cached is not None:
        return cached

    methods: set[str] = set()
    name: str | None = None
    exact_name: str | None = None
    opaque = False
    for route in scope["app"].routes:
        match, _ = route.matches(scope)
        if match is Match.NONE:
            continue
        holder = route.app if isinstance(route, Mount) else route
        route_methods = getattr(holder, "methods", None)
        route_name = getattr(route, "name", None) or getattr(holder, "name", None)
        if route_methods is None:
            opaque = True
            continue
        methods |= set(route_methods)
        if name is None:
            name = route_name
        if exact_name is None and scope["method"] in route_methods:
            exact_name = route_name

    allowed = frozenset(methods | IMPLICIT_METHODS) if methods else frozenset()
    resolved = RoutingMatch(
        methods=frozenset(methods),
        name=exact_name or name,
        opaque=opaque,
        allowed=allowed,
    )
    if resolved.name and scope["method"] in allowed:
        scope[ENDPOINT_OVERRIDE] = resolved.name
    scope[_ROUTING_MATCH] = resolved
    return resolved


def path_is_served(scope: Scope, path: str) -> bool:
    """Whether anything is served at ``path``, asked for as this request asks."""
    probe = dict(scope, path=path)
    probe.pop(_ROUTING_MATCH, None)
    probe.pop(ENDPOINT_OVERRIDE, None)
    return routing_match(probe).served


def attach(target: APIRouter, source: APIRouter) -> None:
    """Add every route of ``source`` to ``target`` as a route of ``target``.

    Routers are composed this way rather than with ``include_router`` so the
    application ends up holding one flat list of routes. Three things read that
    list -- the URL builder, the routing compatibility layer and the
    tunnel-server scope -- and first-match-wins routing makes its order part of
    the application's behaviour, so it is kept plain and explicit.
    """
    for route in source.routes:
        target.add_api_route(
            route.path,
            route.endpoint,
            methods=sorted(route.methods or ()),
            name=route.name,
            dependencies=route.dependencies,
            include_in_schema=False,
        )


class NamedASGIApp:
    """Give a mounted ASGI application an endpoint name and a method set.

    Mounts match on path alone and are not routes, so nothing downstream would
    otherwise know which endpoint served the request, nor which methods the
    mounted application is willing to answer.
    """

    def __init__(self, app: ASGIApp, name: str, methods: list[str] | None = None) -> None:
        self.app = app
        self.name = name
        self.methods = methods or READ_METHODS

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            scope[ENDPOINT_OVERRIDE] = self.name
            scope[ROUTE_DISPATCHED] = True
        await self.app(scope, receive, send)


async def mark_dispatched(request: Request) -> None:
    """Record that a route was entered.

    A dependency of every route, so the request counters can tell a request a
    handler answered from one the router turned away before reaching it.
    """
    request.scope[ROUTE_DISPATCHED] = True


MARK_DISPATCHED = Depends(mark_dispatched)
