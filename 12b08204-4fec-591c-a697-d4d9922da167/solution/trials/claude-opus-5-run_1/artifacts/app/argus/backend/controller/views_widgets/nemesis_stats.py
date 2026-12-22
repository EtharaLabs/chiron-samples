from uuid import UUID

from fastapi import APIRouter, Query
from starlette.responses import Response

from argus.backend.models.web import ArgusUserView
from argus.backend.routing import READ_METHODS
from argus.backend.service.user import api_login_required
from argus.backend.service.views_widgets.nemesis_stats import NemesisStatsService
from argus.backend.util.encoders import ArgusJSONResponse

bp = APIRouter(prefix="/widgets")


@bp.api_route("/nemesis_data", methods=READ_METHODS,
              name="api.view_api.nemesis_stats.get_nemesis_data",
              dependencies=[api_login_required()])
def get_nemesis_data(view_id: UUID = Query(...)) -> Response:
    view: ArgusUserView = ArgusUserView.get(id=view_id)
    service = NemesisStatsService()
    nemesis_data = []
    for test_id in view.tests:
        data = service.get_nemesis_data(test_id)
        nemesis_data.extend(data)
    return ArgusJSONResponse({
        "status": "ok",
        "response": {"nemesis_data": nemesis_data},
    })
