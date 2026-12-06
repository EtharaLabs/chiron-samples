"""Controller-level integration tests for release endpoints in
``argus/backend/controller/admin_api.py``.

URL prefix: ``/admin/api/v1`` (admin_api blueprint nested under admin).

Scope (iteration 8 of the controller coverage matrix):

- ``POST /admin/api/v1/release/create``
- ``POST /admin/api/v1/release/set_perpetual``
- ``POST /admin/api/v1/release/set_state``
- ``POST /admin/api/v1/release/set_dormant``
- ``POST /admin/api/v1/release/edit``
- ``POST /admin/api/v1/release/delete``
- ``GET  /admin/api/v1/releases/get``
"""
from fastapi import FastAPI, Request
from starlette.testclient import TestClient
from starlette.responses import Response
from argus.backend.util.config import Config
from argus.backend.tests._support import test_request, cookie_session
import json
import time
import uuid
import pytest
from argus.backend.tests.util import client_post
ADMIN_PREFIX = '/admin/api/v1'
API_PREFIX = '/api/v1'

@pytest.fixture
def admin_release(asgi_client):
    name = f'admin_iter8_{time.time_ns()}'
    payload = {'release_name': name, 'pretty_name': name, 'perpetual': False}
    resp = client_post(asgi_client, f'{ADMIN_PREFIX}/release/create', payload)
    assert resp.status_code == 200, resp.content
    body = resp.json()
    assert body['status'] == 'ok'
    return body['response']['new_release']

def test_admin_create_release_round_trip(asgi_client):
    name = f'create_release_{time.time_ns()}'
    payload = {'release_name': name, 'pretty_name': 'Pretty Name', 'perpetual': True}
    resp = client_post(asgi_client, f'{ADMIN_PREFIX}/release/create', payload)
    assert resp.status_code == 200, resp.content
    body = resp.json()
    assert body['status'] == 'ok'
    new_release = body['response']['new_release']
    assert new_release['name'] == name
    assert new_release['pretty_name'] == 'Pretty Name'
    assert new_release['perpetual'] is True
    resp = asgi_client.get(f"{API_PREFIX}/release/{new_release['id']}/details")
    assert resp.status_code == 200
    body = resp.json()
    assert body['status'] == 'ok'
    assert body['response']['name'] == name
    assert body['response']['perpetual'] is True

def test_admin_create_release_duplicate_errors(asgi_client, admin_release):
    payload = {'release_name': admin_release['name'], 'pretty_name': admin_release['name'], 'perpetual': False}
    resp = client_post(asgi_client, f'{ADMIN_PREFIX}/release/create', payload)
    assert resp.status_code == 200
    assert resp.json()['status'] == 'error'

def test_admin_set_release_perpetual(asgi_client, admin_release):
    payload = {'release_id': admin_release['id'], 'perpetual': True}
    resp = client_post(asgi_client, f'{ADMIN_PREFIX}/release/set_perpetual', payload)
    assert resp.status_code == 200, resp.content
    assert resp.json()['status'] == 'ok'
    resp = asgi_client.get(f"{API_PREFIX}/release/{admin_release['id']}/details")
    assert resp.status_code == 200
    assert resp.json()['status'] == 'ok'
    assert resp.json()['response']['perpetual'] is True
    resp = client_post(asgi_client, f'{ADMIN_PREFIX}/release/set_perpetual', {'release_id': admin_release['id'], 'perpetual': False})
    assert resp.json()['status'] == 'ok'
    resp = asgi_client.get(f"{API_PREFIX}/release/{admin_release['id']}/details")
    assert resp.status_code == 200
    assert resp.json()['status'] == 'ok'
    assert resp.json()['response']['perpetual'] is False

def test_admin_set_release_state(asgi_client, admin_release):
    payload = {'release_id': admin_release['id'], 'state': False}
    resp = client_post(asgi_client, f'{ADMIN_PREFIX}/release/set_state', payload)
    assert resp.status_code == 200, resp.content
    assert resp.json()['status'] == 'ok'
    resp = asgi_client.get(f"{API_PREFIX}/release/{admin_release['id']}/details")
    assert resp.status_code == 200
    assert resp.json()['status'] == 'ok'
    assert resp.json()['response']['enabled'] is False

def test_admin_set_release_dormant(asgi_client, admin_release):
    payload = {'release_id': admin_release['id'], 'dormant': True}
    resp = client_post(asgi_client, f'{ADMIN_PREFIX}/release/set_dormant', payload)
    assert resp.status_code == 200, resp.content
    assert resp.json()['status'] == 'ok'
    resp = asgi_client.get(f"{API_PREFIX}/release/{admin_release['id']}/details")
    assert resp.status_code == 200
    assert resp.json()['status'] == 'ok'
    assert resp.json()['response']['dormant'] is True

def test_admin_edit_release(asgi_client, admin_release):
    payload = {'id': admin_release['id'], 'pretty_name': 'edited-pretty', 'description': 'edited-desc', 'valid_version_regex': '^\\d+\\.\\d+$', 'enabled': False, 'perpetual': True, 'dormant': True}
    resp = client_post(asgi_client, f'{ADMIN_PREFIX}/release/edit', payload)
    assert resp.status_code == 200, resp.content
    body = resp.json()
    assert body['status'] == 'ok'
    assert body['response']['updated'] is True
    resp = asgi_client.get(f"{API_PREFIX}/release/{admin_release['id']}/details")
    assert resp.status_code == 200
    body = resp.json()
    assert body['status'] == 'ok'
    assert body['response']['pretty_name'] == 'edited-pretty'
    assert body['response']['description'] == 'edited-desc'
    assert body['response']['valid_version_regex'] == '^\\d+\\.\\d+$'
    assert body['response']['enabled'] is False
    assert body['response']['perpetual'] is True
    assert body['response']['dormant'] is True

def test_admin_edit_release_unknown_id_errors(asgi_client):
    payload = {'id': str(uuid.uuid4()), 'pretty_name': 'x', 'description': 'x', 'valid_version_regex': None, 'enabled': True, 'perpetual': False, 'dormant': False}
    resp = client_post(asgi_client, f'{ADMIN_PREFIX}/release/edit', payload)
    assert resp.status_code == 200
    assert resp.json()['status'] == 'error'

def test_admin_delete_release(asgi_client, admin_release):
    resp = client_post(asgi_client, f'{ADMIN_PREFIX}/release/delete', {'releaseId': admin_release['id']})
    assert resp.status_code == 200, resp.content
    body = resp.json()
    assert body['status'] == 'ok'
    assert body['response']['deleted'] is True
    miss = asgi_client.get(f"{API_PREFIX}/release/{admin_release['id']}/details")
    assert miss.status_code == 200
    assert miss.json()['status'] == 'error'

def test_admin_delete_release_unknown_id_errors(asgi_client):
    resp = client_post(asgi_client, f'{ADMIN_PREFIX}/release/delete', {'releaseId': str(uuid.uuid4())})
    assert resp.status_code == 200
    assert resp.json()['status'] == 'error'

def test_admin_get_releases_includes_created(asgi_client, admin_release):
    resp = asgi_client.get(f'{ADMIN_PREFIX}/releases/get')
    assert resp.status_code == 200, resp.content
    body = resp.json()
    assert body['status'] == 'ok'
    assert isinstance(body['response'], list)
    assert any((r['name'] == admin_release['name'] and r['id'] == admin_release['id'] for r in body['response']))

def test_admin_create_release_requires_json_content_type(asgi_client):
    resp = asgi_client.post(f'{ADMIN_PREFIX}/release/create', data='not-json', headers={'content-type': 'text/plain'})
    assert resp.status_code == 200
    assert resp.json()['status'] == 'error'
