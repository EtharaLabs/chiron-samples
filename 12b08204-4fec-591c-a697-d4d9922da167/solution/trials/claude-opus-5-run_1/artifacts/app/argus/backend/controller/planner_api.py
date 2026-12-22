import logging
from uuid import UUID

from fastapi import APIRouter, Body, Query
from starlette.responses import Response

from argus.backend.routing import READ_METHODS
from argus.backend.service.planner_service import CopyPlanPayload, PlanningService, TempPlanPayload
from argus.backend.service.test_lookup import TestLookup
from argus.backend.service.user import api_login_required
from argus.backend.util.encoders import ArgusJSONResponse

bp = APIRouter(prefix="/planning")
LOGGER = logging.getLogger(__name__)


@bp.api_route("/", methods=READ_METHODS, name="api.planning_api.version",
              dependencies=[api_login_required()])
def version() -> Response:
    result = PlanningService().version()

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/plan/{plan_id}/copy/check", methods=READ_METHODS,
              name="api.planning_api.is_plan_eligible_for_copy",
              dependencies=[api_login_required()])
def is_plan_eligible_for_copy(plan_id: UUID, releaseId: str = Query("")) -> Response:
    if not releaseId:
        raise Exception("Missing release id.")

    result = PlanningService().check_plan_copy_eligibility(
        plan_id=plan_id, target_release_id=UUID(releaseId))

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/release/{release_id}/gridview", methods=READ_METHODS,
              name="api.planning_api.grid_view_for_release", dependencies=[api_login_required()])
def grid_view_for_release(release_id: UUID) -> Response:
    result = PlanningService().get_gridview_for_release(release_id=release_id)

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/release/{release_id}/all", methods=READ_METHODS,
              name="api.planning_api.get_plans_for_release", dependencies=[api_login_required()])
def get_plans_for_release(release_id: str) -> Response:
    result = PlanningService().get_plans_for_release(release_id)

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/search", methods=READ_METHODS, name="api.planning_api.search_tests",
              dependencies=[api_login_required()])
def search_tests(query: str | None = Query(None), releaseId: str | None = Query(None)) -> Response:
    service = TestLookup
    if query:
        res = service.test_lookup(query, release_id=releaseId)
    else:
        res = []
    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "hits": res,
            "total": len(res)
        }
    })


@bp.api_route("/group/{group_id}/explode", methods=READ_METHODS,
              name="api.planning_api.explode_group", dependencies=[api_login_required()])
def explode_group(group_id: str) -> Response:
    service = TestLookup
    res = service.explode_group(group_id=group_id)
    return ArgusJSONResponse({
        "status": "ok",
        "response": res
    })


@bp.post("/plan/create", name="api.planning_api.create_plan", dependencies=[api_login_required()])
def create_plan(payload: dict = Body(...)) -> Response:
    result = PlanningService().create_plan(payload)

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/plan/update", name="api.planning_api.update_plan", dependencies=[api_login_required()])
def update_plan(payload: dict = Body(...)) -> Response:
    result = PlanningService().update_plan(payload)

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/plan/copy", name="api.planning_api.copy_plan", dependencies=[api_login_required()])
def copy_plan(payload: dict = Body(...)) -> Response:
    payload["plan"] = TempPlanPayload(**payload["plan"])
    result = PlanningService().copy_plan(CopyPlanPayload(**payload))

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/plan/trigger", name="api.planning_api.trigger_jobs_for_plans",
         dependencies=[api_login_required()])
def trigger_jobs_for_plans(payload: dict = Body(...)) -> Response:
    service = PlanningService()
    result = service.trigger_jobs(payload)

    return ArgusJSONResponse({
        "status": "ok",
        "response": result,
    })


@bp.api_route("/plan/{plan_id}/get", methods=READ_METHODS, name="api.planning_api.get_plan",
              dependencies=[api_login_required()])
def get_plan(plan_id: str) -> Response:
    result = PlanningService().get_plan(plan_id)

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.delete("/plan/{plan_id}/delete", name="api.planning_api.delete_plan",
           dependencies=[api_login_required()])
def delete_plan(plan_id: str, deleteView: int = Query(0)) -> Response:
    result = PlanningService().delete_plan(plan_id, delete_view=bool(deleteView))

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/plan/{plan_id}/owner/set", name="api.planning_api.change_plan_owner",
         dependencies=[api_login_required()])
def change_plan_owner(plan_id: str, payload: dict = Body(...)) -> Response:
    result = PlanningService().change_plan_owner(plan_id=plan_id, new_owner=payload["newOwner"])

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/plan/{plan_id}/resolve_entities", methods=READ_METHODS,
              name="api.planning_api.resolve_plan_entities", dependencies=[api_login_required()])
def resolve_plan_entities(plan_id: str) -> Response:
    service = PlanningService()
    result = service.resolve_plan(plan_id)

    return ArgusJSONResponse({
        "status": "ok",
        "response": result,
    })
