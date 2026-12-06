from pydantic import BaseModel, ConfigDict
from argus.backend.http import validate_json_content, validate_parameter
from fastapi import APIRouter, Request, Query, Body, Depends
from argus.backend.util.config import Config
from argus.backend.http import require_login
import logging
from uuid import UUID
from argus.backend.models.web import ArgusUserView
from argus.backend.service.results_service import ResultsService
from argus.backend.http import ArgusRoute
bp = APIRouter(route_class=ArgusRoute, prefix='/widgets')

@bp.api_route('/summary/versioned_runs', methods=['GET', 'HEAD'], name='api.view_api.summary.get_versioned_runs', dependencies=[Depends(require_login)], response_model=None)
def get_versioned_runs(request: Request, *, query_view_id: UUID | None=Query(None, alias='view_id')):
    query_view_id = str(query_view_id) if query_view_id is not None else None
    validate_parameter(query_view_id, UUID, 'query_view_id')
    view_id = UUID(query_view_id)
    view: ArgusUserView = ArgusUserView.get(id=view_id)
    service = ResultsService()
    versioned_runs = service.get_tests_by_version('scylla-server', view.tests)
    return {'status': 'ok', 'response': versioned_runs}

@bp.api_route('/summary/runs_results', methods=['POST'], name='api.view_api.summary.get_runs_results', dependencies=[Depends(require_login)], response_model=None)
def get_runs_results(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    versioned_runs = body_data
    service = ResultsService()
    response = {}
    for test_id, test_methods in versioned_runs.items():
        response[test_id] = {}
        for method, run in test_methods.items():
            response[test_id][method] = {}
            run_id = run['run_id']
            response[test_id][method][run_id] = service.get_run_results(UUID(test_id), UUID(run_id), key_metrics=['P99 read', 'P99 write', 'duration', 'Throughput write', 'Throughput read', 'allocs_per_op', 'cpu_cycles_per_op', 'instructions_per_op', 'logallocs_per_op'])
    return {'status': 'ok', 'response': response}
bp.routes.sort(key=lambda r: ('{path:path}' in getattr(r, 'path', ''), sum((1 for c in getattr(r, 'path', '') if c == '{')), -len(getattr(r, 'path', ''))))
