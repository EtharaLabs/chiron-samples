from uuid import UUID

from fastapi import APIRouter, Body, Query
from starlette.responses import Response

from argus.backend.models.web import ArgusUserView
from argus.backend.routing import READ_METHODS
from argus.backend.service.user import api_login_required
from argus.backend.service.views_widgets.graphed_stats import GraphedStatsService
from argus.backend.util.encoders import ArgusJSONResponse

bp = APIRouter(prefix="/widgets")


@bp.api_route("/graphed_stats", methods=READ_METHODS,
              name="api.view_api.graphed_stats.get_graphed_stats",
              dependencies=[api_login_required()])
def get_graphed_stats(view_id: UUID = Query(...), filters: str | None = Query(None)) -> Response:
    view: ArgusUserView = ArgusUserView.get(id=view_id)
    service = GraphedStatsService()
    response_data = {
        "test_runs": [],
        "nemesis_data": []
    }

    for test_id in view.tests:
        data = service.get_graphed_stats(test_id, filters)
        response_data["test_runs"].extend(data["test_runs"])
        response_data["nemesis_data"].extend(data["nemesis_data"])
    return ArgusJSONResponse({
        "status": "ok",
        "response": response_data
    })


@bp.post("/runs_details", name="api.view_api.graphed_stats.get_runs_details",
         dependencies=[api_login_required()])
def get_runs_details(data: dict = Body(...)) -> Response:
    """Get detailed information for provided test runs including assignee and attached issues."""
    if not data or "run_ids" not in data:
        raise ValueError("Missing run_ids parameter")

    run_ids = data["run_ids"]
    if not isinstance(run_ids, list):
        raise ValueError("run_ids must be a list")

    service = GraphedStatsService()
    result = service.get_runs_details(run_ids)

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })
