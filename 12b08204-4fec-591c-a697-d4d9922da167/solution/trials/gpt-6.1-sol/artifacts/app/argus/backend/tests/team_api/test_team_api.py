from fastapi import FastAPI, Request
from starlette.testclient import TestClient
from starlette.responses import Response
from argus.backend.util.config import Config
from argus.backend.tests._support import test_request, cookie_session
import uuid
import pytest
from coodie.exceptions import DocumentNotFound
from argus.backend.models.web import Team, User, UserRoles

def _make_user() -> User:
    user = User(id=uuid.uuid4(), username=f'team_user_{uuid.uuid4().hex[:8]}', full_name='Team User', email=f'team_{uuid.uuid4().hex[:8]}@scylladb.com', password='pw', roles=[UserRoles.User.value])
    user.save()
    return user

@pytest.fixture
def team_member():
    return _make_user()

@pytest.fixture
def team_member_2():
    return _make_user()

@pytest.fixture
def create_team(asgi_client):
    """Factory that creates teams via the API and deletes only what it created."""
    created_ids = []

    def _create(name=None, leader_id=None, members=None):
        payload = {'name': name or f'team_{uuid.uuid4().hex[:8]}', 'leader': str(leader_id or test_request.state.user.id), 'members': [str(m) for m in members or []]}
        result = asgi_client.post('/api/v1/team/create', json=payload).json()
        if result.get('status') == 'ok':
            created_ids.append(result['response']['id'])
        return result
    yield _create
    for team_id in created_ids:
        try:
            Team.get(id=uuid.UUID(team_id)).delete()
        except DocumentNotFound:
            pass

def test_team_create_includes_leader_in_members(asgi_client, create_team, team_member):
    res = create_team(members=[team_member.id])
    assert res['status'] == 'ok'
    team_id = res['response']['id']
    fetched = asgi_client.get(f'/api/v1/team/{team_id}/get').json()
    assert fetched['status'] == 'ok'
    member_ids = {str(m) for m in fetched['response']['members']}
    assert str(test_request.state.user.id) in member_ids
    assert str(team_member.id) in member_ids
    assert fetched['response']['leader'] == str(test_request.state.user.id)

def test_team_get_unknown_id_errors(asgi_client):
    res = asgi_client.get(f'/api/v1/team/{uuid.uuid4()}/get').json()
    assert res['status'] == 'error'
    assert 'does not exist' in res['response']['arguments'][0]

def test_team_edit_updates_name_and_members(asgi_client, create_team, team_member, team_member_2):
    created = create_team(members=[team_member.id])['response']
    team_id = created['id']
    res = asgi_client.post(f'/api/v1/team/{team_id}/edit', json={'id': team_id, 'name': 'renamed-team', 'members': [str(team_member_2.id)]}).json()
    assert res['status'] == 'ok'
    assert res['response']['status'] == 'updated'
    fetched = asgi_client.get(f'/api/v1/team/{team_id}/get').json()['response']
    assert fetched['name'] == 'renamed-team'
    member_ids = {str(m) for m in fetched['members']}
    assert str(test_request.state.user.id) in member_ids
    assert str(team_member_2.id) in member_ids
    assert str(team_member.id) not in member_ids

def test_team_edit_by_non_leader_errors(asgi_client, create_team, team_member):
    other_leader = _make_user()
    created = create_team(leader_id=other_leader.id)['response']
    team_id = created['id']
    res = asgi_client.post(f'/api/v1/team/{team_id}/edit', json={'id': team_id, 'name': 'hijack', 'members': []}).json()
    assert res['status'] == 'error'
    assert "doesn't belong to the user" in res['response']['arguments'][0]

def test_team_edit_motd_success(asgi_client, create_team):
    created = create_team()['response']
    team_id = created['id']
    res = asgi_client.post(f'/api/v1/team/{team_id}/motd/edit', json={'id': team_id, 'motd': 'hello-team'}).json()
    assert res['status'] == 'ok'
    fetched = asgi_client.get(f'/api/v1/team/{team_id}/get').json()['response']
    assert fetched['motd'] == 'hello-team'

def test_team_edit_motd_by_non_leader_errors(asgi_client, create_team):
    other_leader = _make_user()
    team_id = create_team(leader_id=other_leader.id)['response']['id']
    res = asgi_client.post(f'/api/v1/team/{team_id}/motd/edit', json={'id': team_id, 'motd': 'nope'}).json()
    assert res['status'] == 'error'
    assert "doesn't belong to the user" in res['response']['arguments'][0]

def test_team_delete_success(asgi_client, create_team):
    team_id = create_team()['response']['id']
    res = asgi_client.delete(f'/api/v1/team/{team_id}/delete').json()
    assert res['status'] == 'ok'
    assert res['response']['status'] == 'deleted'
    after = asgi_client.get(f'/api/v1/team/{team_id}/get').json()
    assert after['status'] == 'error'

def test_team_delete_by_non_leader_errors(asgi_client, create_team):
    other_leader = _make_user()
    team_id = create_team(leader_id=other_leader.id)['response']['id']
    res = asgi_client.delete(f'/api/v1/team/{team_id}/delete').json()
    assert res['status'] == 'error'
    assert "doesn't belong to the user" in res['response']['arguments'][0]

def test_team_delete_unknown_id_errors(asgi_client):
    res = asgi_client.delete(f'/api/v1/team/{uuid.uuid4()}/delete').json()
    assert res['status'] == 'error'
    assert "doesn't exist" in res['response']['arguments'][0]

def test_leader_teams_lists_owned_teams(asgi_client, create_team):
    a = create_team()['response']['id']
    b = create_team()['response']['id']
    res = asgi_client.get(f'/api/v1/team/leader/{test_request.state.user.id}/teams').json()
    assert res['status'] == 'ok'
    ids = {t['id'] for t in res['response']}
    assert {a, b}.issubset(ids)

def test_leader_teams_other_user_empty(asgi_client, create_team):
    create_team()
    other = _make_user()
    res = asgi_client.get(f'/api/v1/team/leader/{other.id}/teams').json()
    assert res['status'] == 'ok'
    assert res['response'] == []

def test_user_teams_includes_owned_and_member(asgi_client, create_team, team_member):
    owned = create_team()['response']['id']
    other_leader = _make_user()
    member_team = create_team(leader_id=other_leader.id, members=[test_request.state.user.id])['response']['id']
    res = asgi_client.get(f'/api/v1/team/user/{test_request.state.user.id}/teams').json()
    assert res['status'] == 'ok'
    ids = {t['id'] for t in res['response']}
    assert owned in ids
    assert member_team in ids

def test_user_jobs_returns_empty_for_unassigned_user(asgi_client):
    user = _make_user()
    res = asgi_client.get(f'/api/v1/team/user/{user.id}/jobs').json()
    assert res['status'] == 'ok'
    assert res['response'] == []
