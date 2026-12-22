"""ASGI middleware that frames every request.

Three concerns live here, outermost first.

:class:`ArgusErrorMiddleware` is the application's exception boundary: anything
a handler, a dependency or the middleware below it raises and no registered
handler claims becomes a response here, never a bare 500 from the server.

:class:`ArgusAuthMiddleware` resolves who is making the request. It sits above
routing because authentication is not a property of the route: a request with a
broken token is refused whether or not the path it asked for exists. It names
the endpoint the path resolves to first, so a refusal is phrased the way that
endpoint phrases its refusals.

:class:`RoutingCompatibilityMiddleware` answers the requests the router itself
answers differently: ``OPTIONS`` on a known path, a known path asked for with
the wrong method, and a path that is only served with a trailing slash.
"""
import logging

from starlette.concurrency import run_in_threadpool
from starlette.datastructures import URL
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp, Receive, Scope, Send

from argus.backend.context import reset_request, set_request
from argus.backend.responses import HTML_MEDIA_TYPE, description_for, http_error_response, redirect
from argus.backend.routing import path_is_served, routing_match

LOGGER = logging.getLogger(__name__)


class ArgusErrorMiddleware:
    """Turn an unclaimed exception into the response its route would produce."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        response_started = False

        async def send_wrapper(message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        request = Request(scope, receive)
        token = set_request(request)
        try:
            await self.app(scope, receive, send_wrapper)
        except Exception as exception:  # noqa: BLE001 -- this is the boundary
            if response_started:
                raise
            # Imported late: the error policy pulls in the service layer.
            from argus.backend.error_handlers import build_error_response
            response = build_error_response(request, exception)
            await response(scope, receive, send)
        finally:
            reset_request(token)


class ArgusAuthMiddleware:
    """Resolve the current user for every request, routed or not."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Imported late: the user service imports the error policy, which
        # imports this module's siblings.
        from argus.backend.context import reset_current_user, set_current_user
        from argus.backend.service.user import load_logged_in_user

        # Name the endpoint before the credential is read: a token that does
        # not resolve is reported in the terms of the endpoint it was offered
        # to, which the API states as its error envelope and a page as a page.
        routing_match(scope)
        request = Request(scope, receive)
        token = set_current_user(await run_in_threadpool(load_logged_in_user, request))
        try:
            await self.app(scope, receive, send)
        finally:
            reset_current_user(token)


class RoutingCompatibilityMiddleware:
    """Serve ``OPTIONS``, wrong-method and trailing-slash answers for any path."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        match = routing_match(scope)
        response: Response | None = None

        if match.opaque:
            # Something answers for itself at this path; leave it alone.
            pass
        elif match.methods:
            allow = ", ".join(sorted(match.allowed))
            if scope["method"] not in match.allowed:
                response = http_error_response(405, description_for(405), headers={"Allow": allow})
            elif scope["method"] == "OPTIONS" and "OPTIONS" not in match.methods:
                response = Response(status_code=200, media_type=HTML_MEDIA_TYPE, headers={"Allow": allow})
        elif not scope["path"].endswith("/"):
            # The path is only served with a trailing slash: send the caller
            # there, keeping their method, as the previous router did.
            if path_is_served(scope, f"{scope['path']}/"):
                url = URL(scope=scope).replace(path=f"{scope['path']}/")
                response = redirect(str(url), code=308)

        if response is not None:
            await response(scope, receive, send)
            return

        await self.app(scope, receive, send)
