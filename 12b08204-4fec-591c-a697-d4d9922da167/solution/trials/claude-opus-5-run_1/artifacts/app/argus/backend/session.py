"""The signed-cookie session and the flashed-message queue built on top of it.

Starlette's :class:`~starlette.middleware.sessions.SessionMiddleware` provides
the cookie itself. Two things are adjusted here so the browser keeps seeing the
cookie it saw before: the cookie carries no ``SameSite`` and no expiry, and a
request that only *reads* the session still answers ``Vary: Cookie``.
"""
import json
from base64 import b64decode, b64encode
from typing import Any

from itsdangerous import TimestampSigner
from itsdangerous.exc import BadSignature
from starlette.datastructures import MutableHeaders, Secret
from starlette.middleware.sessions import Session, SessionMiddleware
from starlette.requests import HTTPConnection, Request
from starlette.types import Message, Receive, Scope, Send

SESSION_COOKIE_NAME = "session"


def session_signer(secret_key: str | Secret) -> TimestampSigner:
    """The signer that seals the session cookie for ``secret_key``."""
    return TimestampSigner(str(secret_key))


def encode_session(signer, data: Any) -> str:
    """The cookie value carrying ``data``, signed."""
    return signer.sign(b64encode(json.dumps(dict(data)).encode("utf-8"))).decode("utf-8")


def decode_session(signer, cookie: str) -> dict:
    """What ``cookie`` carries, or nothing if it was not signed by ``signer``."""
    try:
        return json.loads(b64decode(signer.unsign(cookie.encode("utf-8"))))
    except (BadSignature, ValueError):
        return {}


class TrackedSession(Session):
    """A session that counts reads as an access, so the response can vary on it."""

    def __getitem__(self, key: str) -> Any:
        self.mark_accessed()
        return super().__getitem__(key)

    def get(self, key: str, default: Any = None) -> Any:
        self.mark_accessed()
        return super().get(key, default)

    def __contains__(self, key: object) -> bool:
        self.mark_accessed()
        return super().__contains__(key)

    def pop(self, key: str, *args: Any) -> Any:
        self.mark_accessed()
        return super().pop(key, *args)


#: Attributes the session cookie has always carried, in the order it carried
#: them: no ``SameSite``, no ``Secure``, and no expiry, so the cookie lives as
#: long as the browser session does.
_COOKIE_FLAGS = "HttpOnly; Path=/"
_EXPIRED_COOKIE_FLAGS = "Expires=Thu, 01 Jan 1970 00:00:00 GMT; Max-Age=0; HttpOnly; Path=/"


def _vary_on_cookie(headers: MutableHeaders) -> None:
    """Answer ``Vary: Cookie``, once, however many reasons there are to."""
    listed = {value.strip().lower() for value in headers.get("vary", "").split(",")}
    if "cookie" not in listed:
        headers.add_vary_header("Cookie")


class ArgusSessionMiddleware(SessionMiddleware):
    """The signed session cookie, with reads counting as an access.

    Starlette signs and unsigns; the cookie it writes is spelled out here so it
    keeps the attributes, and only the attributes, browsers have been given.
    """

    def __init__(self, app, secret_key: str | Secret, session_cookie: str = SESSION_COOKIE_NAME) -> None:
        super().__init__(app, secret_key=secret_key, session_cookie=session_cookie, max_age=None)
        self.signer = session_signer(secret_key)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return

        connection = HTTPConnection(scope)
        cookie = connection.cookies.get(self.session_cookie)
        session = TrackedSession(decode_session(self.signer, cookie) if cookie else {})
        scope["session"] = session

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                current: Session = scope["session"]
                headers = MutableHeaders(scope=message)
                if current.accessed:
                    _vary_on_cookie(headers)
                if not current:
                    # A session emptied while serving clears the cookie, even
                    # when the request arrived without one.
                    if current.modified:
                        headers.append("Set-Cookie", f"{self.session_cookie}=; {_EXPIRED_COOKIE_FLAGS}")
                        _vary_on_cookie(headers)
                elif current.modified:
                    data = encode_session(self.signer, current)
                    headers.append("Set-Cookie", f"{self.session_cookie}={data}; {_COOKIE_FLAGS}")
                    _vary_on_cookie(headers)
            await send(message)

        await self.app(scope, receive, send_wrapper)


FLASH_KEY = "_flashes"
_FLASH_CACHE = "argus_flashed_messages"


def flash(request: Request, message: str, category: str = "message") -> None:
    """Queue ``message`` for display on the next page the user is shown."""
    flashes = list(request.session.get(FLASH_KEY, []))
    flashes.append([category, message])
    request.session[FLASH_KEY] = flashes


def get_flashed_messages(
    request: Request,
    with_categories: bool = False,
    category_filter: tuple[str, ...] = (),
) -> list:
    """Drain the queued messages, once per request."""
    flashes = request.scope.get(_FLASH_CACHE)
    if flashes is None:
        flashes = request.session.pop(FLASH_KEY) if FLASH_KEY in request.session else []
        flashes = [tuple(entry) for entry in flashes]
        request.scope[_FLASH_CACHE] = flashes
    if category_filter:
        flashes = [entry for entry in flashes if entry[0] in category_filter]
    if not with_categories:
        return [message for _, message in flashes]
    return flashes
