from pydantic import BaseModel, ConfigDict
from argus.backend.http import validate_parameter
from fastapi import APIRouter, Request, Depends, Query
from argus.backend.util.config import Config
from argus.backend.http import require_login
import logging
from uuid import UUID
from argus.backend.service.views_widgets.pytest import PytestViewService
from argus.backend.http import ArgusRoute
bp = APIRouter(route_class=ArgusRoute, prefix='/widgets')

@bp.api_route('/pytest/view', methods=['GET', 'HEAD'], name='api.view_api.pytest.get_versioned_runs', dependencies=[Depends(require_login)], response_model=None)
def get_versioned_runs(request: Request):
    service = PytestViewService()
    return {'status': 'ok', 'response': 0}

@bp.api_route('/pytest/release/{release_id}/results', methods=['GET', 'HEAD'], name='api.view_api.pytest.get_release_pytest_results', dependencies=[Depends(require_login)], response_model=None)
def get_release_pytest_results(request: Request, release_id: UUID, *, test: str | None=Query(None), limit: int=Query(500), before: int | None=Query(None), after: int | None=Query(None), query: str | None=Query(None), enabled_statuses: list[str]=Query([], alias='status[]'), filters: list[str]=Query([], alias='filters[]'), markers: list[str]=Query([], alias='markers[]')):
    release_id = str(release_id) if release_id is not None else None
    validate_parameter(release_id, UUID, 'release_id')
    release_id = UUID(release_id)
    service = PytestViewService()
    res = service.result_filter(test=test, limit=limit, before=before, after=after, query=query, enabled_statuses=enabled_statuses, filters=filters, markers=markers)
    return {'status': 'ok', 'response': res}

@bp.api_route('/pytest/view/{view_id}/results', methods=['GET', 'HEAD'], name='api.view_api.pytest.get_view_pytest_results', dependencies=[Depends(require_login)], response_model=None)
def get_view_pytest_results(request: Request, view_id: str, *, test: str | None=Query(None), limit: int=Query(500), before: int | None=Query(None), after: int | None=Query(None), query: str | None=Query(None), enabled_statuses: list[str]=Query([], alias='status[]'), filters: list[str]=Query([], alias='filters[]'), markers: list[str]=Query([], alias='markers[]')):
    service = PytestViewService()
    res = service.result_filter(test=test, limit=limit, before=before, after=after, query=query, enabled_statuses=enabled_statuses, filters=filters, markers=markers)
    return {'status': 'ok', 'response': res}

@bp.api_route('/pytest/results', methods=['GET', 'HEAD'], name='api.view_api.pytest.get_pytest_results', dependencies=[Depends(require_login)], response_model=None)
def get_pytest_results(request: Request, test: str | None=Query(None), limit: int=Query(500), before: int | None=Query(None), after: int | None=Query(None), query: str | None=Query(None), enabled_statuses: list[str]=Query([], alias='status[]'), filters: list[str]=Query([], alias='filters[]'), markers: list[str]=Query([], alias='markers[]')):
    service = PytestViewService()
    res = service.result_filter(test=test, limit=limit, before=before, after=after, query=query, enabled_statuses=enabled_statuses, filters=filters, markers=markers)
    return {'status': 'ok', 'response': res}

@bp.api_route('/pytest/{test_name:path}/{id}/fields', methods=['GET', 'HEAD'], name='api.view_api.pytest.get_user_fields_for_test', dependencies=[Depends(require_login)], response_model=None)
def get_user_fields_for_test(request: Request, test_name: str, id: str):
    service = PytestViewService()
    res = service.get_user_fields_for_result(test_name, id)
    return {'status': 'ok', 'response': res}
bp.routes.sort(key=lambda r: ('{path:path}' in getattr(r, 'path', ''), sum((1 for c in getattr(r, 'path', '') if c == '{')), -len(getattr(r, 'path', ''))))
