from pydantic import BaseModel, ConfigDict
from argus.backend.http import validate_json_content, validate_parameter
from fastapi import APIRouter, Request, Body, Depends
from argus.backend.util.config import Config
from argus.backend.http import require_login
import logging
import logging
from uuid import UUID
from argus.backend.error_handlers import handle_api_exception
from argus.backend.models.web import User
from argus.backend.service.argus_service import ArgusService
from argus.backend.service.team_manager_service import TeamManagerService
from argus.backend.http import ArgusRoute
bp = APIRouter(route_class=ArgusRoute, prefix='/team')
LOGGER = logging.getLogger(__name__)

class TeamCreateBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    leader: object
    members: object
    name: object

@bp.api_route('/create', methods=['POST'], name='api.team_api.team_create', dependencies=[Depends(require_login)], response_model=None)
def team_create(request: Request, *, body_data: TeamCreateBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    result = TeamManagerService().create_team(name=payload['name'], leader=UUID(payload['leader']), members=[UUID(m) for m in payload['members']])
    return {'status': 'ok', 'response': result}

@bp.api_route('/{team_id}/get', methods=['GET', 'HEAD'], name='api.team_api.team_get', dependencies=[Depends(require_login)], response_model=None)
def team_get(request: Request, team_id: UUID):
    team_id = str(team_id) if team_id is not None else None
    validate_parameter(team_id, UUID, 'team_id')
    result = TeamManagerService().get_team_by_id(UUID(team_id))
    return {'status': 'ok', 'response': result}

@bp.api_route('/{team_id}/delete', methods=['DELETE'], name='api.team_api.team_delete', dependencies=[Depends(require_login)], response_model=None)
def team_delete(request: Request, team_id: UUID):
    team_id = str(team_id) if team_id is not None else None
    validate_parameter(team_id, UUID, 'team_id')
    TeamManagerService().delete_team(UUID(team_id), request=request)
    return {'status': 'ok', 'response': {'team_id': team_id, 'status': 'deleted'}}

class TeamEditBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    id: object
    members: object
    name: object

@bp.api_route('/{team_id}/edit', methods=['POST'], name='api.team_api.team_edit', dependencies=[Depends(require_login)], response_model=None)
def team_edit(request: Request, team_id: str, *, body_data: TeamEditBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    team = TeamManagerService().edit_team(team_id=UUID(payload['id']), name=payload['name'], members=[UUID(m) for m in payload['members']], request=request)
    return {'status': 'ok', 'response': {'team_id': team_id, 'status': 'updated', 'team': team}}

class TeamEditMotdBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    id: object
    motd: object

@bp.api_route('/{team_id}/motd/edit', methods=['POST'], name='api.team_api.team_edit_motd', dependencies=[Depends(require_login)], response_model=None)
def team_edit_motd(request: Request, team_id: str, *, body_data: TeamEditMotdBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    TeamManagerService().edit_team_motd(team_id=UUID(payload['id']), message=payload['motd'], request=request)
    return {'status': 'ok', 'response': {'team_id': team_id, 'status': 'updated'}}

@bp.api_route('/user/{user_id}/teams', methods=['GET', 'HEAD'], name='api.team_api.user_teams', dependencies=[Depends(require_login)], response_model=None)
def user_teams(request: Request, user_id: UUID):
    user_id = str(user_id) if user_id is not None else None
    validate_parameter(user_id, UUID, 'user_id')
    result = TeamManagerService().get_users_teams(user_id=UUID(user_id))
    return {'status': 'ok', 'response': result}

@bp.api_route('/user/{user_id}/jobs', methods=['GET', 'HEAD'], name='api.team_api.user_jobs', dependencies=[Depends(require_login)], response_model=None)
def user_jobs(request: Request, user_id: UUID):
    user_id = str(user_id) if user_id is not None else None
    validate_parameter(user_id, UUID, 'user_id')
    user = User.get(id=UUID(user_id))
    result = list(ArgusService().get_jobs_for_user(user))
    return {'status': 'ok', 'response': result}

@bp.api_route('/leader/{user_id}/teams', methods=['GET', 'HEAD'], name='api.team_api.leader_teams', dependencies=[Depends(require_login)], response_model=None)
def leader_teams(request: Request, user_id: UUID):
    user_id = str(user_id) if user_id is not None else None
    validate_parameter(user_id, UUID, 'user_id')
    result = TeamManagerService().get_teams_for_user(user_id=UUID(user_id))
    return {'status': 'ok', 'response': result}
bp.routes.sort(key=lambda r: ('{path:path}' in getattr(r, 'path', ''), sum((1 for c in getattr(r, 'path', '') if c == '{')), -len(getattr(r, 'path', ''))))
