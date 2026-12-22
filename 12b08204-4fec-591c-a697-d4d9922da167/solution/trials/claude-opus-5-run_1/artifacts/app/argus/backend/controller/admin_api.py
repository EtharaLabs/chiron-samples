from dataclasses import asdict
import logging
from typing import TypedDict
from uuid import UUID

from fastapi import APIRouter, Body, Query, Request
from starlette.responses import Response

from argus.backend.models.web import User, UserRoles
from argus.backend.routing import READ_METHODS
from argus.backend.service.release_manager import ReleaseEditPayload, ReleaseManagerService
from argus.backend.service.tunnel_service import ProxyTunnelConfigPayload, TunnelService
from argus.backend.service.user import UserService, api_login_required, check_roles
from argus.backend.util.common import optional_payload
from argus.backend.util.encoders import ArgusJSONResponse

bp = APIRouter(prefix="/api/v1")
LOGGER = logging.getLogger(__name__)

ACTIVE_ONLY_MAP = {
    "true": True,
    "false": False,
}

#: The role check runs before the login check, so an anonymous caller is told
#: it is forbidden rather than that it is unauthenticated.
_ADMIN_ONLY = [check_roles(UserRoles.Admin, api_view=True), api_login_required()]


class ProxyTunnelActivePayload(TypedDict):
    is_active: bool


class ProxyTunnelConfigCreatePayload(ProxyTunnelConfigPayload):
    pass


def parse_active_only(value: str | None) -> bool | None:
    if value is None:
        return None
    lowered = value.strip().lower()
    if lowered not in ACTIVE_ONLY_MAP:
        raise Exception("active_only must be one of: true,false")
    return ACTIVE_ONLY_MAP[lowered]


@bp.api_route("/", methods=READ_METHODS, name="admin.admin_api.index", dependencies=_ADMIN_ONLY)
def index() -> Response:
    return ArgusJSONResponse({
        "version": "v1"
    })


@bp.post("/release/create", name="admin.admin_api.create_release", dependencies=_ADMIN_ONLY)
def create_release(payload: dict = Body(...)) -> Response:
    release = ReleaseManagerService().create_release(**payload)

    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "new_release": release
        }
    })


@bp.post("/release/set_perpetual", name="admin.admin_api.set_release_perpetual",
         dependencies=_ADMIN_ONLY)
def set_release_perpetual(payload: dict = Body(...)) -> Response:
    result = ReleaseManagerService().set_release_perpetuality(**payload)
    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "updated": result
        }
    })


@bp.post("/release/set_state", name="admin.admin_api.set_release_state", dependencies=_ADMIN_ONLY)
def set_release_state(payload: dict = Body(...)) -> Response:
    result = ReleaseManagerService().set_release_state(**payload)

    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "updated": result
        }
    })


@bp.post("/release/set_dormant", name="admin.admin_api.set_release_dormancy",
         dependencies=_ADMIN_ONLY)
def set_release_dormancy(payload: dict = Body(...)) -> Response:
    result = ReleaseManagerService().set_release_dormancy(**payload)

    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "updated": result
        }
    })


@bp.post("/release/edit", name="admin.admin_api.edit_release", dependencies=_ADMIN_ONLY)
def edit_release(payload: dict = Body(...)) -> Response:
    request_payload: ReleaseEditPayload = payload
    result = ReleaseManagerService().edit_release(request_payload)

    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "updated": result
        }
    })


@bp.post("/release/delete", name="admin.admin_api.delete_release", dependencies=_ADMIN_ONLY)
def delete_release(payload: dict = Body(...)) -> Response:
    result = ReleaseManagerService().delete_release(release_id=payload["releaseId"])

    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "deleted": result
        }
    })


@bp.post("/group/create", name="admin.admin_api.create_group", dependencies=_ADMIN_ONLY)
def create_group(payload: dict = Body(...)) -> Response:
    group = ReleaseManagerService().create_group(**payload)

    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "new_group": group
        }
    })


@bp.post("/group/update", name="admin.admin_api.update_group", dependencies=_ADMIN_ONLY)
def update_group(payload: dict = Body(...)) -> Response:
    result = ReleaseManagerService().update_group(**payload)
    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "updated": result
        }
    })


@bp.post("/group/delete", name="admin.admin_api.delete_group", dependencies=_ADMIN_ONLY)
def delete_group(payload: dict = Body(...)) -> Response:
    result = ReleaseManagerService().delete_group(**payload)

    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "deleted": result
        }
    })


@bp.post("/test/create", name="admin.admin_api.create_test", dependencies=_ADMIN_ONLY)
def create_test(payload: dict = Body(...)) -> Response:
    test = ReleaseManagerService().create_test(**payload)
    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "new_test": test
        }
    })


@bp.post("/test/update", name="admin.admin_api.update_test", dependencies=_ADMIN_ONLY)
def update_test(payload: dict = Body(...)) -> Response:
    result = ReleaseManagerService().update_test(**payload)
    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "updated": result
        }
    })


@bp.post("/test/batch_move", name="admin.admin_api.batch_move_tests", dependencies=_ADMIN_ONLY)
def batch_move_tests(payload: dict = Body(...)) -> Response:
    result = ReleaseManagerService().batch_move_tests(**payload)
    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "moved": result
        }
    })


@bp.post("/test/delete", name="admin.admin_api.delete_test", dependencies=_ADMIN_ONLY)
def delete_test(payload: dict = Body(...)) -> Response:
    result = ReleaseManagerService().delete_test(**payload)

    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "deleted": result
        }
    })


@bp.api_route("/releases/get", methods=READ_METHODS, name="admin.admin_api.get_releases",
              dependencies=_ADMIN_ONLY)
def get_releases() -> Response:
    releases = ReleaseManagerService().get_releases()
    return ArgusJSONResponse({
        "status": "ok",
        "response": releases
    })


@bp.api_route("/groups/get", methods=READ_METHODS, name="admin.admin_api.get_groups_for_release",
              dependencies=_ADMIN_ONLY)
def get_groups_for_release(releaseId: str = Query("")) -> Response:
    if not releaseId:
        raise Exception("ReleaseId not provided in the request")
    groups = ReleaseManagerService().get_groups(release_id=UUID(releaseId))

    return ArgusJSONResponse({
        "status": "ok",
        "response": groups
    })


@bp.api_route("/tests/get", methods=READ_METHODS, name="admin.admin_api.get_tests_for_group",
              dependencies=_ADMIN_ONLY)
def get_tests_for_group(groupId: str = Query("")) -> Response:
    if not groupId:
        raise Exception("GroupId not provided in the request")
    tests = ReleaseManagerService().get_tests(group_id=UUID(groupId))
    return ArgusJSONResponse({
        "status": "ok",
        "response": tests
    })


@bp.post("/release/test/state/toggle", name="admin.admin_api.quick_toggle_test_enabled",
         dependencies=_ADMIN_ONLY)
def quick_toggle_test_enabled(payload: dict = Body(...)) -> Response:
    res = ReleaseManagerService().toggle_test_enabled(
        test_id=payload["entityId"], new_state=payload["state"])
    return ArgusJSONResponse({
        "status": "ok",
        "response": res
    })


@bp.post("/release/group/state/toggle", name="admin.admin_api.quick_toggle_group_enabled",
         dependencies=_ADMIN_ONLY)
def quick_toggle_group_enabled(payload: dict = Body(...)) -> Response:
    res = ReleaseManagerService().toggle_group_enabled(
        group_id=payload["entityId"], new_state=payload["state"])
    return ArgusJSONResponse({
        "status": "ok",
        "response": res
    })


@bp.api_route("/users", methods=READ_METHODS, name="admin.admin_api.user_info",
              dependencies=_ADMIN_ONLY)
def user_info() -> Response:
    result = UserService().get_users_privileged()

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/user/{user_id}/email/set", name="admin.admin_api.user_change_email",
         dependencies=_ADMIN_ONLY)
def user_change_email(user_id: UUID, payload: dict = Body(...)) -> Response:
    user = User.get(id=user_id)
    result = UserService().update_email(user=user, new_email=payload["newEmail"])

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/user/{user_id}/delete", name="admin.admin_api.user_delete", dependencies=_ADMIN_ONLY)
def user_delete(user_id: str) -> Response:
    result = UserService().delete_user(user_id=user_id)

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/user/{user_id}/password/set", name="admin.admin_api.user_change_password",
         dependencies=_ADMIN_ONLY)
def user_change_password(user_id: UUID, payload: dict = Body(...)) -> Response:
    user = User.get(id=user_id)
    result = UserService().update_password(
        user=user, old_password="", new_password=payload["newPassword"], force=True)

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/user/{user_id}/admin/toggle", name="admin.admin_api.user_toggle_admin",
         dependencies=_ADMIN_ONLY)
def user_toggle_admin(user_id: str) -> Response:
    result = UserService().toggle_admin(user_id=user_id)

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/proxy-tunnel/config", methods=READ_METHODS,
              name="admin.admin_api.get_proxy_tunnel_config", dependencies=_ADMIN_ONLY)
def get_proxy_tunnel_config(tunnel_id: str | None = Query(None)) -> Response:
    config = TunnelService().get_proxy_tunnel_config(tunnel_id=tunnel_id)
    return ArgusJSONResponse({
        "status": "ok",
        "response": asdict(config) if config else None,
    })


@bp.api_route("/proxy-tunnel/configs", methods=READ_METHODS,
              name="admin.admin_api.list_proxy_tunnel_configs", dependencies=_ADMIN_ONLY)
def list_proxy_tunnel_configs(active_only: str | None = Query(None)) -> Response:
    configs = TunnelService().list_proxy_tunnel_configs(active_only=parse_active_only(active_only))
    return ArgusJSONResponse({
        "status": "ok",
        "response": [asdict(row) for row in configs],
    })


@bp.post("/proxy-tunnel/config", name="admin.admin_api.save_proxy_tunnel_config",
         dependencies=_ADMIN_ONLY)
def save_proxy_tunnel_config(payload: dict = Body(...)) -> Response:
    config = TunnelService().save_proxy_tunnel_config(payload)
    return ArgusJSONResponse({
        "status": "ok",
        "response": asdict(config),
    })


@bp.delete("/proxy-tunnel/config/{tunnel_id}", name="admin.admin_api.delete_proxy_tunnel_config",
           dependencies=_ADMIN_ONLY)
async def delete_proxy_tunnel_config(request: Request, tunnel_id: UUID) -> Response:
    # The body is optional: a bare DELETE removes the configuration and leaves
    # the service account it belongs to alone.
    payload = await optional_payload(request) or {}
    delete_user = bool(payload.get("delete_user", False))
    TunnelService().delete_proxy_tunnel_config(tunnel_id, delete_user=delete_user)
    return ArgusJSONResponse({"status": "ok", "response": {"deleted": True, "user_deleted": delete_user}})


@bp.post("/proxy-tunnel/config/{tunnel_id}/active",
         name="admin.admin_api.set_proxy_tunnel_config_active", dependencies=_ADMIN_ONLY)
def set_proxy_tunnel_config_active(tunnel_id: UUID, payload: dict = Body(...)) -> Response:
    config = TunnelService().set_proxy_tunnel_config_active(tunnel_id, payload["is_active"])
    return ArgusJSONResponse({
        "status": "ok",
        "response": asdict(config),
    })


@bp.api_route("/ssh/keys", methods=READ_METHODS, name="admin.admin_api.list_ssh_keys",
              dependencies=_ADMIN_ONLY)
def list_ssh_keys() -> Response:
    keys = TunnelService().list_keys()
    return ArgusJSONResponse({
        "status": "ok",
        "response": [asdict(row) for row in keys],
    })


@bp.delete("/ssh/keys/{key_id}", name="admin.admin_api.delete_ssh_key", dependencies=_ADMIN_ONLY)
def delete_ssh_key(key_id: UUID) -> Response:
    TunnelService().delete_key(key_id)
    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "deleted": True,
        },
    })
