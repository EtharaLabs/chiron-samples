from fastapi import FastAPI, Request
from starlette.testclient import TestClient
from starlette.responses import Response
from argus.backend.util.config import Config
from argus.backend.tests._support import test_request, cookie_session
import uuid
import pytest

@pytest.fixture
def empty_view(asgi_client):
    name = f'graphs_view_{uuid.uuid4().hex[:8]}'
    res = asgi_client.post('/api/v1/views/create', json={'name': name, 'items': [], 'settings': '{}'}).json()
    return res['response']

def test_graph_views_empty_view(asgi_client, empty_view):
    res = asgi_client.get(f"/api/v1/views/widgets/graphs/graph_views?view_id={empty_view['id']}").json()
    assert res['status'] == 'ok'
    assert res['response'] == {}
    assert res['tests_details'] == {}

def test_graph_views_with_test_no_graph_views(asgi_client, fake_test):
    name = f'graphs_view_{uuid.uuid4().hex[:8]}'
    view = asgi_client.post('/api/v1/views/create', json={'name': name, 'items': [f'test:{fake_test.id}'], 'settings': '{}'}).json()['response']
    res = asgi_client.get(f"/api/v1/views/widgets/graphs/graph_views?view_id={view['id']}").json()
    assert res['status'] == 'ok'
    assert res['response'][str(fake_test.id)] == []
    assert res['tests_details'] == {}

def test_graph_views_unknown_view_errors(asgi_client):
    res = asgi_client.get(f'/api/v1/views/widgets/graphs/graph_views?view_id={uuid.uuid4()}').json()
    assert res['status'] == 'error'
    assert res['response']['exception'] == 'DocumentNotFound'

def test_graph_views_with_seeded_graph_view(asgi_client, seeded_view_with_run, graph_view_for_test):
    """A test that has an ArgusGraphView attached surfaces in tests_details."""
    res = asgi_client.get(f'/api/v1/views/widgets/graphs/graph_views?view_id={seeded_view_with_run.view_id}').json()
    assert res['status'] == 'ok'
    test_id = seeded_view_with_run.test_id
    assert test_id in res['tests_details']
    assert 'name' in res['tests_details'][test_id]
    assert test_id in res['response']
