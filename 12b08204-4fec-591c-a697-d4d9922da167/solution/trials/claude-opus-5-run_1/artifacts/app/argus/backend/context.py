"""The request currently being served, and the identity behind it.

The web layer resolves both once, in
:class:`argus.backend.middleware.ArgusAuthMiddleware`, and the service and
logging layers read them back from here. A :class:`~contextvars.ContextVar` is
what makes that work for both kinds of handler Starlette runs: ``async def``
handlers share the request's task context, and ``def`` handlers run in a worker
thread that Starlette starts with a copy of it.

Only these two live here. Everything else a handler needs comes in through its
signature.
"""
from contextvars import ContextVar, Token
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from starlette.requests import Request

    from argus.backend.models.web import User


_CURRENT_USER: ContextVar[Optional["User"]] = ContextVar("argus_current_user", default=None)
_CURRENT_REQUEST: ContextVar[Optional["Request"]] = ContextVar("argus_current_request", default=None)


def set_current_user(user: Optional["User"]) -> Token:
    """Bind ``user`` to the current context, returning a reset token."""
    return _CURRENT_USER.set(user)


def reset_current_user(token: Token) -> None:
    _CURRENT_USER.reset(token)


def get_current_user() -> Optional["User"]:
    """The user behind the request being served, or ``None`` when anonymous."""
    return _CURRENT_USER.get()


def set_request(request: Optional["Request"]) -> Token:
    """Bind ``request`` to the current context, returning a reset token.

    Only the log formatter reads this: a log line written while serving names
    the URL, the caller's address and the endpoint. Handlers take the request
    as an argument instead.
    """
    return _CURRENT_REQUEST.set(request)


def reset_request(token: Token) -> None:
    _CURRENT_REQUEST.reset(token)


def get_request() -> Optional["Request"]:
    """The request being served in this context, or ``None`` outside one."""
    return _CURRENT_REQUEST.get()
