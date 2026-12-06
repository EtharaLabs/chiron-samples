from pydantic import BaseModel, ConfigDict
from argus.backend.http import validate_json_content, validate_parameter
from fastapi import APIRouter, Request, Query, Body, Depends
from argus.backend.util.config import Config
from argus.backend.http import require_login, require_roles
import logging
from dataclasses import asdict
import logging
from typing import TypedDict
from uuid import UUID
from argus.backend.error_handlers import handle_api_exception
from argus.backend.service.release_manager import ReleaseEditPayload, ReleaseManagerService
from argus.backend.service.tunnel_service import ProxyTunnelConfigPayload, TunnelService
from argus.backend.service.user import UserService
from argus.backend.models.web import User, UserRoles
from argus.backend.http import ArgusRoute
bp = APIRouter(route_class=ArgusRoute, prefix='/api/v1')
LOGGER = logging.getLogger(__name__)
ACTIVE_ONLY_MAP = {'true': True, 'false': False}

class ProxyTunnelActivePayload(TypedDict):
    is_active: bool

class ProxyTunnelConfigCreatePayload(ProxyTunnelConfigPayload):
    pass

def parse_active_only(value: str | None) -> bool | None:
    if value is None:
        return None
    lowered = value.strip().lower()
    if lowered not in ACTIVE_ONLY_MAP:
        raise Exception('active_only must be one of: true,false')
    return ACTIVE_ONLY_MAP[lowered]

@bp.api_route('/', methods=['GET', 'HEAD'], name='admin.admin_api.index', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def index(request: Request):
    return {'version': 'v1'}

@bp.api_route('/release/create', methods=['POST'], name='admin.admin_api.create_release', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def create_release(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = body_data
    release = ReleaseManagerService().create_release(**payload, request=request)
    return {'status': 'ok', 'response': {'new_release': release}}

@bp.api_route('/release/set_perpetual', methods=['POST'], name='admin.admin_api.set_release_perpetual', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def set_release_perpetual(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = body_data
    result = ReleaseManagerService().set_release_perpetuality(**payload, request=request)
    return {'status': 'ok', 'response': {'updated': result}}

@bp.api_route('/release/set_state', methods=['POST'], name='admin.admin_api.set_release_state', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def set_release_state(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = body_data
    result = ReleaseManagerService().set_release_state(**payload, request=request)
    return {'status': 'ok', 'response': {'updated': result}}

@bp.api_route('/release/set_dormant', methods=['POST'], name='admin.admin_api.set_release_dormancy', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def set_release_dormancy(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = body_data
    result = ReleaseManagerService().set_release_dormancy(**payload, request=request)
    return {'status': 'ok', 'response': {'updated': result}}

@bp.api_route('/release/edit', methods=['POST'], name='admin.admin_api.edit_release', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def edit_release(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload: ReleaseEditPayload = body_data
    result = ReleaseManagerService().edit_release(payload, request=request)
    return {'status': 'ok', 'response': {'updated': result}}

class DeleteReleaseBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    releaseId: object

@bp.api_route('/release/delete', methods=['POST'], name='admin.admin_api.delete_release', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def delete_release(request: Request, *, body_data: DeleteReleaseBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    result = ReleaseManagerService().delete_release(release_id=payload['releaseId'], request=request)
    return {'status': 'ok', 'response': {'deleted': result}}

@bp.api_route('/group/create', methods=['POST'], name='admin.admin_api.create_group', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def create_group(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = body_data
    group = ReleaseManagerService().create_group(**payload, request=request)
    return {'status': 'ok', 'response': {'new_group': group}}

@bp.api_route('/group/update', methods=['POST'], name='admin.admin_api.update_group', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def update_group(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = body_data
    result = ReleaseManagerService().update_group(**payload, request=request)
    return {'status': 'ok', 'response': {'updated': result}}

@bp.api_route('/group/delete', methods=['POST'], name='admin.admin_api.delete_group', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def delete_group(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = body_data
    result = ReleaseManagerService().delete_group(**payload, request=request)
    return {'status': 'ok', 'response': {'deleted': result}}

@bp.api_route('/test/create', methods=['POST'], name='admin.admin_api.create_test', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def create_test(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = body_data
    test = ReleaseManagerService().create_test(**payload, request=request)
    return {'status': 'ok', 'response': {'new_test': test}}

@bp.api_route('/test/update', methods=['POST'], name='admin.admin_api.update_test', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def update_test(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = body_data
    result = ReleaseManagerService().update_test(**payload, request=request)
    return {'status': 'ok', 'response': {'updated': result}}

@bp.api_route('/test/batch_move', methods=['POST'], name='admin.admin_api.batch_move_tests', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def batch_move_tests(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = body_data
    result = ReleaseManagerService().batch_move_tests(**payload, request=request)
    return {'status': 'ok', 'response': {'moved': result}}

@bp.api_route('/test/delete', methods=['POST'], name='admin.admin_api.delete_test', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def delete_test(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = body_data
    result = ReleaseManagerService().delete_test(**payload, request=request)
    return {'status': 'ok', 'response': {'deleted': result}}

@bp.api_route('/releases/get', methods=['GET', 'HEAD'], name='admin.admin_api.get_releases', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def get_releases(request: Request):
    releases = ReleaseManagerService().get_releases()
    return {'status': 'ok', 'response': releases}

@bp.api_route('/groups/get', methods=['GET', 'HEAD'], name='admin.admin_api.get_groups_for_release', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def get_groups_for_release(request: Request, *, query_releaseId: UUID | None=Query(..., alias='releaseId')):
    query_releaseId = str(query_releaseId) if query_releaseId is not None else None
    validate_parameter(query_releaseId, UUID, 'query_releaseId')
    release_id = query_releaseId
    if not release_id:
        raise Exception('ReleaseId not provided in the request')
    groups = ReleaseManagerService().get_groups(release_id=UUID(release_id))
    return {'status': 'ok', 'response': groups}

@bp.api_route('/tests/get', methods=['GET', 'HEAD'], name='admin.admin_api.get_tests_for_group', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def get_tests_for_group(request: Request, *, query_groupId: UUID | None=Query(..., alias='groupId')):
    query_groupId = str(query_groupId) if query_groupId is not None else None
    validate_parameter(query_groupId, UUID, 'query_groupId')
    group_id = query_groupId
    if not group_id:
        raise Exception('GroupId not provided in the request')
    tests = ReleaseManagerService().get_tests(group_id=UUID(group_id))
    return {'status': 'ok', 'response': tests}

class QuickToggleTestEnabledBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    entityId: object
    state: object

@bp.api_route('/release/test/state/toggle', methods=['POST'], name='admin.admin_api.quick_toggle_test_enabled', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def quick_toggle_test_enabled(request: Request, *, body_data: QuickToggleTestEnabledBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    res = ReleaseManagerService().toggle_test_enabled(test_id=payload['entityId'], new_state=payload['state'], request=request)
    return {'status': 'ok', 'response': res}

class QuickToggleGroupEnabledBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    entityId: object
    state: object

@bp.api_route('/release/group/state/toggle', methods=['POST'], name='admin.admin_api.quick_toggle_group_enabled', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def quick_toggle_group_enabled(request: Request, *, body_data: QuickToggleGroupEnabledBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    res = ReleaseManagerService().toggle_group_enabled(group_id=payload['entityId'], new_state=payload['state'], request=request)
    return {'status': 'ok', 'response': res}

@bp.api_route('/users', methods=['GET', 'HEAD'], name='admin.admin_api.user_info', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def user_info(request: Request):
    result = UserService().get_users_privileged()
    return {'status': 'ok', 'response': result}

class UserChangeEmailBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    newEmail: object

@bp.api_route('/user/{user_id}/email/set', methods=['POST'], name='admin.admin_api.user_change_email', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def user_change_email(request: Request, user_id: UUID, *, body_data: UserChangeEmailBody=Body(...)):
    body_data = body_data.model_dump()
    user_id = str(user_id) if user_id is not None else None
    validate_parameter(user_id, UUID, 'user_id')
    validate_json_content(request)
    payload = body_data
    user = User.get(id=UUID(user_id))
    result = UserService().update_email(user=user, new_email=payload['newEmail'], request=request)
    return {'status': 'ok', 'response': result}

@bp.api_route('/user/{user_id}/delete', methods=['POST'], name='admin.admin_api.user_delete', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def user_delete(request: Request, user_id: str):
    result = UserService().delete_user(user_id=user_id, request=request)
    return {'status': 'ok', 'response': result}

class UserChangePasswordBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    newPassword: object

@bp.api_route('/user/{user_id}/password/set', methods=['POST'], name='admin.admin_api.user_change_password', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def user_change_password(request: Request, user_id: UUID, *, body_data: UserChangePasswordBody=Body(...)):
    body_data = body_data.model_dump()
    user_id = str(user_id) if user_id is not None else None
    validate_parameter(user_id, UUID, 'user_id')
    validate_json_content(request)
    payload = body_data
    user = User.get(id=UUID(user_id))
    result = UserService().update_password(user=user, old_password='', new_password=payload['newPassword'], force=True, request=request)
    return {'status': 'ok', 'response': result}

@bp.api_route('/user/{user_id}/admin/toggle', methods=['POST'], name='admin.admin_api.user_toggle_admin', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def user_toggle_admin(request: Request, user_id: str):
    result = UserService().toggle_admin(user_id=user_id, request=request)
    return {'status': 'ok', 'response': result}

@bp.api_route('/proxy-tunnel/config', methods=['GET', 'HEAD'], name='admin.admin_api.get_proxy_tunnel_config', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def get_proxy_tunnel_config(request: Request, *, query_tunnel_id: str | None=Query(None, alias='tunnel_id')):
    tunnel_id = query_tunnel_id
    config = TunnelService().get_proxy_tunnel_config(tunnel_id=tunnel_id)
    return {'status': 'ok', 'response': asdict(config) if config else None}

@bp.api_route('/proxy-tunnel/configs', methods=['GET', 'HEAD'], name='admin.admin_api.list_proxy_tunnel_configs', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def list_proxy_tunnel_configs(request: Request, *, query_active_only: str | None=Query(None, alias='active_only')):
    active_only = parse_active_only(query_active_only)
    configs = TunnelService().list_proxy_tunnel_configs(active_only=active_only)
    return {'status': 'ok', 'response': [asdict(row) for row in configs]}

@bp.api_route('/proxy-tunnel/config', methods=['POST'], name='admin.admin_api.save_proxy_tunnel_config', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def save_proxy_tunnel_config(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload: ProxyTunnelConfigCreatePayload = body_data
    config = TunnelService().save_proxy_tunnel_config(payload, request=request)
    return {'status': 'ok', 'response': asdict(config)}

@bp.api_route('/proxy-tunnel/config/{tunnel_id}', methods=['DELETE'], name='admin.admin_api.delete_proxy_tunnel_config', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def delete_proxy_tunnel_config(request: Request, tunnel_id: UUID, *, body_data: object=Body(None)):
    tunnel_id = str(tunnel_id) if tunnel_id is not None else None
    validate_parameter(tunnel_id, UUID, 'tunnel_id')
    payload = body_data or {}
    delete_user = bool(payload.get('delete_user', False))
    TunnelService().delete_proxy_tunnel_config(UUID(tunnel_id), delete_user=delete_user, request=request)
    return {'status': 'ok', 'response': {'deleted': True, 'user_deleted': delete_user}}

class SetProxyTunnelConfigActiveBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    is_active: object

@bp.api_route('/proxy-tunnel/config/{tunnel_id}/active', methods=['POST'], name='admin.admin_api.set_proxy_tunnel_config_active', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def set_proxy_tunnel_config_active(request: Request, tunnel_id: UUID, *, body_data: SetProxyTunnelConfigActiveBody=Body(...)):
    body_data = body_data.model_dump()
    tunnel_id = str(tunnel_id) if tunnel_id is not None else None
    validate_parameter(tunnel_id, UUID, 'tunnel_id')
    validate_json_content(request)
    payload: ProxyTunnelActivePayload = body_data
    config = TunnelService().set_proxy_tunnel_config_active(UUID(tunnel_id), payload['is_active'], request=request)
    return {'status': 'ok', 'response': asdict(config)}

@bp.api_route('/ssh/keys', methods=['GET', 'HEAD'], name='admin.admin_api.list_ssh_keys', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def list_ssh_keys(request: Request):
    keys = TunnelService().list_keys()
    return {'status': 'ok', 'response': [asdict(row) for row in keys]}

@bp.api_route('/ssh/keys/{key_id}', methods=['DELETE'], name='admin.admin_api.delete_ssh_key', dependencies=[Depends(require_roles(UserRoles.Admin, api=True)), Depends(require_login)], response_model=None)
def delete_ssh_key(request: Request, key_id: UUID):
    key_id = str(key_id) if key_id is not None else None
    validate_parameter(key_id, UUID, 'key_id')
    TunnelService().delete_key(UUID(key_id), request=request)
    return {'status': 'ok', 'response': {'deleted': True}}
bp.routes.sort(key=lambda r: ('{path:path}' in getattr(r, 'path', ''), sum((1 for c in getattr(r, 'path', '') if c == '{')), -len(getattr(r, 'path', ''))))
