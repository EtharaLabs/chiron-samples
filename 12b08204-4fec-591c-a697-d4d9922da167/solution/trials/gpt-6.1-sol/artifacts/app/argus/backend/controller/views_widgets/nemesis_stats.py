from pydantic import BaseModel, ConfigDict
from argus.backend.http import validate_parameter
from fastapi import APIRouter, Request, Query, Depends
from argus.backend.util.config import Config
from argus.backend.http import require_login
import logging
from uuid import UUID
from argus.backend.models.web import ArgusUserView
from argus.backend.service.views_widgets.nemesis_stats import NemesisStatsService
from argus.backend.http import ArgusRoute
bp = APIRouter(route_class=ArgusRoute, prefix='/widgets')

@bp.api_route('/nemesis_data', methods=['GET', 'HEAD'], name='api.view_api.nemesis_stats.get_nemesis_data', dependencies=[Depends(require_login)], response_model=None)
def get_nemesis_data(request: Request, *, query_view_id: UUID | None=Query(None, alias='view_id')):
    query_view_id = str(query_view_id) if query_view_id is not None else None
    validate_parameter(query_view_id, UUID, 'query_view_id')
    view_id = UUID(query_view_id)
    view: ArgusUserView = ArgusUserView.get(id=view_id)
    service = NemesisStatsService()
    nemesis_data = []
    for test_id in view.tests:
        data = service.get_nemesis_data(test_id)
        nemesis_data.extend(data)
    return {'status': 'ok', 'response': {'nemesis_data': nemesis_data}}
bp.routes.sort(key=lambda r: ('{path:path}' in getattr(r, 'path', ''), sum((1 for c in getattr(r, 'path', '') if c == '{')), -len(getattr(r, 'path', ''))))
