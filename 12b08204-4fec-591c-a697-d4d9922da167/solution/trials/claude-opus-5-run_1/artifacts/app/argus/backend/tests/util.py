from contextlib import contextmanager

from starlette.testclient import TestClient

from argus.backend.session import (
    SESSION_COOKIE_NAME,
    decode_session,
    encode_session,
    session_signer,
)
from argus.backend.util.config import Config


def client_post(client: TestClient, path: str, payload: dict | None = None):
    return client.post(path, json=payload or {})


@contextmanager
def session_transaction(client: TestClient):
    """Read and edit the session the test client carries.

    The session lives in a signed cookie, so a test that needs the application
    to start from a particular session state cannot just assign to a dict: it
    has to seal one the way a response would. Yields the session as a plain
    dict and seals whatever is left in it back into the client's cookie jar.
    """
    signer = session_signer(Config.require("SECRET_KEY"))
    # The jar keys a cookie by (domain, path, name), so the session written
    # here has to land under the same domain the application's own cookie
    # does, or the client ends up carrying two of them.
    host = client.base_url.host
    domain = host if "." in host else f"{host}.local"
    cookie = client.cookies.get(SESSION_COOKIE_NAME, domain=domain)
    data = decode_session(signer, cookie) if cookie else {}
    yield data
    client.cookies.delete(SESSION_COOKIE_NAME)
    if data:
        client.cookies.set(SESSION_COOKIE_NAME, encode_session(signer, data), domain=domain)
