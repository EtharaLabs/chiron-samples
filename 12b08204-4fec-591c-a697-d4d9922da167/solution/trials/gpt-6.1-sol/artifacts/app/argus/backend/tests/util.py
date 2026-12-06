from fastapi import FastAPI, Request
from starlette.testclient import TestClient
from starlette.responses import Response
from argus.backend.util.config import Config
from argus.backend.tests._support import test_request, cookie_session
import json

def client_post(asgi_client, path: str, payload: dict | None=None):
    return asgi_client.post(path, data=json.dumps(payload or {}), headers={'content-type': 'application/json'})
