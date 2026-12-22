import logging
from uuid import UUID

from fastapi import APIRouter, Body
from starlette.responses import Response

from argus.backend.models.web import User
from argus.backend.routing import READ_METHODS
from argus.backend.service.argus_service import ArgusService
from argus.backend.service.team_manager_service import TeamManagerService
from argus.backend.service.user import api_login_required
from argus.backend.util.encoders import ArgusJSONResponse

bp = APIRouter(prefix="/team")
LOGGER = logging.getLogger(__name__)


@bp.post("/create", name="api.team_api.team_create", dependencies=[api_login_required()])
def team_create(payload: dict = Body(...)) -> Response:
    result = TeamManagerService().create_team(
        name=payload["name"],
        leader=UUID(payload["leader"]),
        members=[UUID(m) for m in payload["members"]],
    )

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/user/{user_id}/teams", methods=READ_METHODS, name="api.team_api.user_teams",
              dependencies=[api_login_required()])
def user_teams(user_id: UUID) -> Response:
    result = TeamManagerService().get_users_teams(user_id=user_id)

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/user/{user_id}/jobs", methods=READ_METHODS, name="api.team_api.user_jobs",
              dependencies=[api_login_required()])
def user_jobs(user_id: UUID) -> Response:
    user = User.get(id=user_id)
    result = list(ArgusService().get_jobs_for_user(user))

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/leader/{user_id}/teams", methods=READ_METHODS, name="api.team_api.leader_teams",
              dependencies=[api_login_required()])
def leader_teams(user_id: UUID) -> Response:
    result = TeamManagerService().get_teams_for_user(user_id=user_id)

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/{team_id}/get", methods=READ_METHODS, name="api.team_api.team_get",
              dependencies=[api_login_required()])
def team_get(team_id: UUID) -> Response:
    result = TeamManagerService().get_team_by_id(team_id)

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.delete("/{team_id}/delete", name="api.team_api.team_delete",
           dependencies=[api_login_required()])
def team_delete(team_id: UUID) -> Response:
    TeamManagerService().delete_team(team_id)

    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "team_id": str(team_id),
            "status": "deleted",
        }
    })


@bp.post("/{team_id}/edit", name="api.team_api.team_edit", dependencies=[api_login_required()])
def team_edit(team_id: UUID, payload: dict = Body(...)) -> Response:
    team = TeamManagerService().edit_team(
        team_id=UUID(payload["id"]),
        name=payload["name"],
        members=[UUID(m) for m in payload["members"]],
    )

    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "team_id": str(team_id),
            "status": "updated",
            "team": team,
        }
    })


@bp.post("/{team_id}/motd/edit", name="api.team_api.team_edit_motd",
         dependencies=[api_login_required()])
def team_edit_motd(team_id: UUID, payload: dict = Body(...)) -> Response:
    TeamManagerService().edit_team_motd(
        team_id=UUID(payload["id"]),
        message=payload["motd"],
    )

    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "team_id": str(team_id),
            "status": "updated",
        }
    })
