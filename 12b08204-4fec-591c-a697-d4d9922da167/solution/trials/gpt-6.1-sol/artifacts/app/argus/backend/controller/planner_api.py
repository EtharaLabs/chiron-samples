from pydantic import BaseModel, ConfigDict
from argus.backend.http import validate_json_content, validate_parameter
from fastapi import APIRouter, Request, Query, Body, Depends
from argus.backend.util.config import Config
from argus.backend.http import require_login
import logging
import logging
from uuid import UUID
from argus.backend.error_handlers import handle_api_exception
from argus.backend.service.planner_service import CopyPlanPayload, PlanningService, TempPlanPayload
from argus.backend.service.test_lookup import TestLookup
from argus.backend.http import ArgusRoute
bp = APIRouter(route_class=ArgusRoute, prefix='/planning')
LOGGER = logging.getLogger(__name__)

@bp.api_route('/', methods=['GET', 'HEAD'], name='api.planning_api.version', dependencies=[Depends(require_login)], response_model=None)
def version(request: Request):
    result = PlanningService().version()
    return {'status': 'ok', 'response': result}

@bp.api_route('/plan/{plan_id}/copy/check', methods=['GET', 'HEAD'], name='api.planning_api.is_plan_eligible_for_copy', dependencies=[Depends(require_login)], response_model=None)
def is_plan_eligible_for_copy(request: Request, plan_id: UUID, *, query_releaseId: UUID | None=Query(..., alias='releaseId')):
    query_releaseId = str(query_releaseId) if query_releaseId is not None else None
    plan_id = str(plan_id) if plan_id is not None else None
    validate_parameter(plan_id, UUID, 'plan_id')
    validate_parameter(query_releaseId, UUID, 'query_releaseId')
    release_id = query_releaseId
    if not release_id:
        raise Exception('Missing release id.')
    result = PlanningService().check_plan_copy_eligibility(plan_id=UUID(plan_id), target_release_id=UUID(release_id))
    return {'status': 'ok', 'response': result}

@bp.api_route('/release/{release_id}/gridview', methods=['GET', 'HEAD'], name='api.planning_api.grid_view_for_release', dependencies=[Depends(require_login)], response_model=None)
def grid_view_for_release(request: Request, release_id: UUID):
    release_id = str(release_id) if release_id is not None else None
    validate_parameter(release_id, UUID, 'release_id')
    result = PlanningService().get_gridview_for_release(release_id=UUID(release_id))
    return {'status': 'ok', 'response': result}

@bp.api_route('/search', methods=['GET', 'HEAD'], name='api.planning_api.search_tests', dependencies=[Depends(require_login)], response_model=None)
def search_tests(request: Request, *, query_query: str | None=Query(None, alias='query'), query_releaseId: str | None=Query(None, alias='releaseId')):
    query = query_query
    release_id = query_releaseId
    service = TestLookup
    if query:
        res = service.test_lookup(query, release_id=release_id)
    else:
        res = []
    return {'status': 'ok', 'response': {'hits': res, 'total': len(res)}}

@bp.api_route('/group/{group_id}/explode', methods=['GET', 'HEAD'], name='api.planning_api.explode_group', dependencies=[Depends(require_login)], response_model=None)
def explode_group(request: Request, group_id: str):
    service = TestLookup
    res = service.explode_group(group_id=group_id)
    return {'status': 'ok', 'response': res}

@bp.api_route('/plan/{plan_id}/get', methods=['GET', 'HEAD'], name='api.planning_api.get_plan', dependencies=[Depends(require_login)], response_model=None)
def get_plan(request: Request, plan_id: str):
    result = PlanningService().get_plan(plan_id)
    return {'status': 'ok', 'response': result}

@bp.api_route('/release/{release_id}/all', methods=['GET', 'HEAD'], name='api.planning_api.get_plans_for_release', dependencies=[Depends(require_login)], response_model=None)
def get_plans_for_release(request: Request, release_id: str):
    result = PlanningService().get_plans_for_release(release_id)
    return {'status': 'ok', 'response': result}

@bp.api_route('/plan/create', methods=['POST'], name='api.planning_api.create_plan', dependencies=[Depends(require_login)], response_model=None)
def create_plan(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = body_data
    result = PlanningService().create_plan(payload, request=request)
    return {'status': 'ok', 'response': result}

@bp.api_route('/plan/update', methods=['POST'], name='api.planning_api.update_plan', dependencies=[Depends(require_login)], response_model=None)
def update_plan(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = body_data
    result = PlanningService().update_plan(payload, request=request)
    return {'status': 'ok', 'response': result}

class CopyPlanBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    plan: object

@bp.api_route('/plan/copy', methods=['POST'], name='api.planning_api.copy_plan', dependencies=[Depends(require_login)], response_model=None)
def copy_plan(request: Request, *, body_data: CopyPlanBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    payload['plan'] = TempPlanPayload(**payload['plan'])
    result = PlanningService().copy_plan(CopyPlanPayload(**payload), request=request)
    return {'status': 'ok', 'response': result}

@bp.api_route('/plan/{plan_id}/delete', methods=['DELETE'], name='api.planning_api.delete_plan', dependencies=[Depends(require_login)], response_model=None)
def delete_plan(request: Request, plan_id: str, *, query_deleteView: int | None=Query('0', alias='deleteView')):
    query_deleteView = str(query_deleteView) if query_deleteView is not None else None
    validate_parameter(query_deleteView, int, 'query_deleteView')
    delete_view = bool(int(query_deleteView))
    result = PlanningService().delete_plan(plan_id, delete_view=delete_view, request=request)
    return {'status': 'ok', 'response': result}

class ChangePlanOwnerBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    newOwner: object

@bp.api_route('/plan/{plan_id}/owner/set', methods=['POST'], name='api.planning_api.change_plan_owner', dependencies=[Depends(require_login)], response_model=None)
def change_plan_owner(request: Request, plan_id: str, *, body_data: ChangePlanOwnerBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    result = PlanningService().change_plan_owner(plan_id=plan_id, new_owner=payload['newOwner'], request=request)
    return {'status': 'ok', 'response': result}

@bp.api_route('/plan/{plan_id}/resolve_entities', methods=['GET', 'HEAD'], name='api.planning_api.resolve_plan_entities', dependencies=[Depends(require_login)], response_model=None)
def resolve_plan_entities(request: Request, plan_id: str):
    service = PlanningService()
    result = service.resolve_plan(plan_id)
    return {'status': 'ok', 'response': result}

@bp.api_route('/plan/trigger', methods=['POST'], name='api.planning_api.trigger_jobs_for_plans', dependencies=[Depends(require_login)], response_model=None)
def trigger_jobs_for_plans(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = body_data
    service = PlanningService()
    result = service.trigger_jobs(payload, request=request)
    return {'status': 'ok', 'response': result}
bp.routes.sort(key=lambda r: ('{path:path}' in getattr(r, 'path', ''), sum((1 for c in getattr(r, 'path', '') if c == '{')), -len(getattr(r, 'path', ''))))
