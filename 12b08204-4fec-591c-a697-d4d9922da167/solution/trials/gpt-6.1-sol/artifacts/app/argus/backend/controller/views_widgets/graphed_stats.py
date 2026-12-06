from pydantic import BaseModel, ConfigDict
from argus.backend.http import validate_json_content, validate_parameter
from fastapi import APIRouter, Request, Query, Body, Depends
from argus.backend.util.config import Config
from argus.backend.http import require_login
import logging
from uuid import UUID
from argus.backend.models.web import ArgusUserView
from argus.backend.service.views_widgets.graphed_stats import GraphedStatsService
from argus.backend.http import ArgusRoute
bp = APIRouter(route_class=ArgusRoute, prefix='/widgets')

@bp.api_route('/graphed_stats', methods=['GET', 'HEAD'], name='api.view_api.graphed_stats.get_graphed_stats', dependencies=[Depends(require_login)], response_model=None)
def get_graphed_stats(request: Request, *, query_view_id: UUID | None=Query(None, alias='view_id'), query_filters: str | None=Query(None, alias='filters')):
    query_view_id = str(query_view_id) if query_view_id is not None else None
    validate_parameter(query_view_id, UUID, 'query_view_id')
    view_id = UUID(query_view_id)
    view: ArgusUserView = ArgusUserView.get(id=view_id)
    service = GraphedStatsService()
    response_data = {'test_runs': [], 'nemesis_data': []}
    filters = query_filters
    for test_id in view.tests:
        data = service.get_graphed_stats(test_id, filters, request=request)
        response_data['test_runs'].extend(data['test_runs'])
        response_data['nemesis_data'].extend(data['nemesis_data'])
    return {'status': 'ok', 'response': response_data}

class GetRunsDetailsBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    run_ids: object

@bp.api_route('/runs_details', methods=['POST'], name='api.view_api.graphed_stats.get_runs_details', dependencies=[Depends(require_login)], response_model=None)
def get_runs_details(request: Request, *, body_data: GetRunsDetailsBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    'Get detailed information for provided test runs including assignee and attached issues.'
    data = body_data
    if not data or 'run_ids' not in data:
        raise ValueError('Missing run_ids parameter')
    run_ids = data['run_ids']
    if not isinstance(run_ids, list):
        raise ValueError('run_ids must be a list')
    service = GraphedStatsService()
    result = service.get_runs_details(run_ids, request=request)
    return {'status': 'ok', 'response': result}
bp.routes.sort(key=lambda r: ('{path:path}' in getattr(r, 'path', ''), sum((1 for c in getattr(r, 'path', '') if c == '{')), -len(getattr(r, 'path', ''))))
