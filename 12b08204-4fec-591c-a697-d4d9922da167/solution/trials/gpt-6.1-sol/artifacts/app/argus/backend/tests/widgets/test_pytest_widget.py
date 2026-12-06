from fastapi import FastAPI, Request
from starlette.testclient import TestClient
from starlette.responses import Response
from argus.backend.util.config import Config
from argus.backend.tests._support import test_request, cookie_session
import uuid
from datetime import datetime, timezone
import pytest

def test_pytest_view_returns_zero(asgi_client):
    res = asgi_client.get('/api/v1/views/widgets/pytest/view').json()
    assert res['status'] == 'ok'
    assert res['response'] == 0

def _bracket_params() -> str:
    after = int(datetime(2020, 1, 1, tzinfo=timezone.utc).timestamp())
    before = int(datetime(2030, 1, 1, tzinfo=timezone.utc).timestamp())
    return f'after={after}&before={before}'

def test_pytest_view_results_empty(asgi_client):
    view_id = uuid.uuid4()
    marker = f'__widget_empty_marker_{uuid.uuid4().hex}__'
    res = asgi_client.get(f'/api/v1/views/widgets/pytest/view/{view_id}/results?{_bracket_params()}&test={marker}').json()
    assert res['status'] == 'ok'
    body = res['response']
    assert body['total'] == 0
    assert body['hits'] == []
    assert body['pieChart'] == {}
    assert 'labels' in body['barChart'] and 'datasets' in body['barChart']

def test_pytest_release_results_empty(asgi_client):
    release_id = uuid.uuid4()
    marker = f'__widget_empty_marker_{uuid.uuid4().hex}__'
    res = asgi_client.get(f'/api/v1/views/widgets/pytest/release/{release_id}/results?{_bracket_params()}&test={marker}').json()
    assert res['status'] == 'ok'
    body = res['response']
    assert body['total'] == 0
    assert body['hits'] == []

def test_pytest_user_fields_for_unknown_returns_empty(asgi_client):
    test_name = 'tests/some_test.py::test_thing'
    iso_id = datetime(2024, 1, 1, tzinfo=timezone.utc).isoformat()
    res = asgi_client.get(f'/api/v1/views/widgets/pytest/{test_name}/{iso_id}/fields').json()
    assert res['status'] == 'ok'
    assert res['response'] == {}

def test_pytest_user_fields_invalid_id_errors(asgi_client):
    res = asgi_client.get('/api/v1/views/widgets/pytest/foo.py::bar/not-a-date/fields').json()
    assert res['status'] == 'error'

def test_pytest_view_results_with_seeded_row(asgi_client, seeded_pytest_row):
    """A seeded pytest row appears in result_filter output (via barChart/pieChart)."""
    view_id = uuid.uuid4()
    res = asgi_client.get(f'/api/v1/views/widgets/pytest/view/{view_id}/results?{_bracket_params()}&status[]=passed').json()
    assert res['status'] == 'ok'
    body = res['response']
    assert any((hit['name'] == seeded_pytest_row['name'] for hit in body['hits'])), body['hits'][:3]
    assert body['pieChart'].get('passed', 0) >= 1

def test_pytest_user_fields_for_seeded_row(asgi_client, seeded_pytest_row):
    """get_user_fields_for_result returns the user_fields submitted with the row."""
    res = asgi_client.get(f"/api/v1/views/widgets/pytest/{seeded_pytest_row['name']}/{seeded_pytest_row['iso_id']}/fields").json()
    assert res['status'] == 'ok'
    assert res['response'] == {'SCYLLA_MODE': 'release'}
