from fastapi import FastAPI, Request
from starlette.testclient import TestClient
from starlette.responses import Response
from argus.backend.util.config import Config
from contextlib import contextmanager
from starlette.requests import Request
from itsdangerous import URLSafeTimedSerializer, BadSignature
from hashlib import sha1
from argus.backend.util.config import Config
test_request = Request({'type': 'http', 'method': 'GET', 'path': '/', 'headers': [], 'session': {}})

@contextmanager
def cookie_session(client):
    signer = URLSafeTimedSerializer(Config.load_yaml_config().get('SECRET_KEY', ''), salt='cookie-session', signer_kwargs={'key_derivation': 'hmac', 'digest_method': sha1})
    try:
        session = signer.loads(client.cookies.get('session', ''))
    except BadSignature:
        session = {}
    yield session
    client.cookies.clear()
    client.cookies.set('session', signer.dumps(session), domain='testserver.local', path='/')
