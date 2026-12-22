"""Building URLs for named routes, and reading the name of the matched route.

Route names are the application's stable vocabulary: templates link to them,
the API hands them out in JSON, the Prometheus counters label by them, and the
SSH-tunnel scope is expressed in terms of them. They are therefore resolved
against the live router rather than hard-coded anywhere.

The router is registered once, by :func:`argus.backend.app.create_app`, because
URLs are also built outside request handling -- notification bodies and e-mail
reports both link back into the UI.
"""
from typing import Any, Iterable, Sequence
from urllib.parse import quote, urlencode

from starlette.requests import Request
from starlette.routing import BaseRoute

# Characters the previous URL builder left unencoded in a generated query
# string. Keeping the same set keeps generated links identical.
_QUERY_SAFE = "!$'()*,/:;?@"
_PATH_SAFE = "/!$&'()*+,:;=@~-._"

_ROUTES: Sequence[BaseRoute] = []

#: Scope key naming the endpoint when it is not a route (a mount).
ENDPOINT_OVERRIDE = "argus_endpoint"
#: Scope key recording that the request reached a route or a mount.
ROUTE_DISPATCHED = "argus_route_dispatched"


def register_routes(routes: Sequence[BaseRoute]) -> None:
    """Record the application's routes for request-independent URL building."""
    global _ROUTES
    _ROUTES = routes


def endpoint_name(request: Request) -> str | None:
    """The name of the route serving this request, or ``None`` if none served it.

    Requests a route refused before being entered -- the wrong method, or a
    missing trailing slash -- never reach the router, so a route in the scope
    means that route is the one answering.
    """
    override = request.scope.get(ENDPOINT_OVERRIDE)
    if override:
        return override
    route = request.scope.get("route")
    return getattr(route, "name", None) if route is not None else None


def full_path(request: Request) -> str:
    """Path plus query string, with the ``?`` always present."""
    query = request.scope.get("query_string", b"").decode("latin-1")
    return f"{request.url.path}?{query}"


def _query_string(values: dict[str, Any]) -> str:
    items: list[tuple[str, str]] = []
    for key, value in values.items():
        if value is None:
            continue
        if isinstance(value, (list, tuple, set)):
            items.extend((key, str(item)) for item in value if item is not None)
        else:
            items.append((key, str(value)))
    return urlencode(items, safe=_QUERY_SAFE, quote_via=quote)


def _build(routes: Iterable[BaseRoute], name: str, values: dict[str, Any]) -> str:
    candidates = [route for route in routes if getattr(route, "name", None) == name]
    if not candidates:
        raise LookupError(f"No route named {name!r}")

    supplied = set(values)
    best: tuple[BaseRoute, set[str]] | None = None
    for route in candidates:
        params = set(getattr(route, "param_convertors", {}) or {})
        if not params <= supplied:
            continue
        if best is None or len(params) > len(best[1]):
            best = (route, params)
    if best is None:
        missing = sorted(set(getattr(candidates[0], "param_convertors", {})) - supplied)
        raise LookupError(f"Route {name!r} is missing parameters: {missing}")

    route, params = best
    path = str(route.url_path_for(name, **{key: values[key] for key in params}))
    path = quote(path, safe=_PATH_SAFE)
    query = _query_string({key: value for key, value in values.items() if key not in params})
    return f"{path}?{query}" if query else path


def url_path_for(name: str, **values: Any) -> str:
    """Build the path (plus query string) of the route called ``name``.

    Values naming a path parameter fill it in; everything else becomes a query
    parameter.
    """
    return _build(_ROUTES, name, values)


def url_for(request: Request, name: str, _external: bool = False, _anchor: str | None = None, **values: Any) -> str:
    """Build a URL for ``name`` in the context of ``request``."""
    url = _build(request.app.routes, name, values)
    if _anchor:
        url = f"{url}#{quote(_anchor, safe=_PATH_SAFE)}"
    if _external:
        url = f"{request.url.scheme}://{request.url.netloc}{url}"
    return url
