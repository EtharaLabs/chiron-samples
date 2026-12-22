"""The signed cookie that keeps the OAuth2 state between the two requests
of the authorization code flow.

The cookie has the same name, format and signature as the one the original
application used, so a client can use it with either version.
"""

import hashlib

from itsdangerous import BadSignature, URLSafeTimedSerializer

from api.config import settings

COOKIE_NAME = 'session'


def _serializer():
    return URLSafeTimedSerializer(
        settings.SECRET_KEY,
        salt='cookie-session',
        signer_kwargs={'key_derivation': 'hmac',
                       'digest_method': hashlib.sha1},
    )


def load_session(request):
    value = request.cookies.get(COOKIE_NAME)
    if not value:
        return {}
    try:
        data = _serializer().loads(value)
    except BadSignature:
        return {}
    return data if isinstance(data, dict) else {}


def session_cookie(data):
    value = _serializer().dumps(data)
    return f'{COOKIE_NAME}={value}; HttpOnly; Path=/'
