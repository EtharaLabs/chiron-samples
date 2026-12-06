from argus.backend.http import JSONResponse
from pydantic import BaseModel, ConfigDict
from argus.backend.http import validate_json_content, validate_parameter
from fastapi import APIRouter, Request, Query, Body, Depends
from argus.backend.util.config import Config
from argus.backend.http import require_login
import logging
from datetime import UTC, datetime
from argus.backend.error_handlers import handle_api_exception
from argus.backend.plugins.sct.testrun import SCTEventSeverity
from argus.backend.plugins.sct.service import SCTService, SCTServiceException
from argus.backend.http import ArgusRoute
bp = APIRouter(route_class=ArgusRoute, prefix='/sct')

class SctSubmitPackagesBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    packages: object

@bp.api_route('/{run_id}/packages/submit', methods=['POST'], name='api.client_api.sct_api.sct_submit_packages', dependencies=[Depends(require_login)], response_model=None)
def sct_submit_packages(request: Request, run_id: str, *, body_data: SctSubmitPackagesBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    result = SCTService.submit_packages(run_id=run_id, packages=payload['packages'], request=request)
    return {'status': 'ok', 'response': result}

class SctSubmitScreenshotsBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    screenshot_links: object

@bp.api_route('/{run_id}/screenshots/submit', methods=['POST'], name='api.client_api.sct_api.sct_submit_screenshots', dependencies=[Depends(require_login)], response_model=None)
def sct_submit_screenshots(request: Request, run_id: str, *, body_data: SctSubmitScreenshotsBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    result = SCTService.submit_screenshots(run_id=run_id, screenshot_links=payload['screenshot_links'], request=request)
    return {'status': 'ok', 'response': result}

class SctSetRunnerBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    backend: object
    private_ip: object
    public_ip: object
    region: object

@bp.api_route('/{run_id}/sct_runner/set', methods=['POST'], name='api.client_api.sct_api.sct_set_runner', dependencies=[Depends(require_login)], response_model=None)
def sct_set_runner(request: Request, run_id: str, *, body_data: SctSetRunnerBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    result = SCTService.set_sct_runner(run_id=run_id, public_ip=payload['public_ip'], private_ip=payload['private_ip'], region=payload['region'], backend=payload['backend'], name=payload.get('name'), request=request)
    return {'status': 'ok', 'response': result}

@bp.api_route('/{run_id}/resource/all', methods=['GET', 'HEAD'], name='api.client_api.sct_api.sct_resource_all', dependencies=[Depends(require_login)], response_model=None)
def sct_resource_all(request: Request, run_id: str):
    result = SCTService.get_resources(run_id=run_id)
    return {'status': 'ok', 'response': result}

@bp.api_route('/{run_id}/resource/{name}/get', methods=['GET', 'HEAD'], name='api.client_api.sct_api.sct_resource_get', dependencies=[Depends(require_login)], response_model=None)
def sct_resource_get(request: Request, run_id: str, name: str):
    result = SCTService.get_resource(run_id=run_id, name=name)
    return {'status': 'ok', 'response': result}

class SctResourceCreateBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    resource: object

@bp.api_route('/{run_id}/resource/create', methods=['POST'], name='api.client_api.sct_api.sct_resource_create', dependencies=[Depends(require_login)], response_model=None)
def sct_resource_create(request: Request, run_id: str, *, body_data: SctResourceCreateBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    result = SCTService.create_resource(run_id=run_id, resource_details=payload['resource'], request=request)
    return {'status': 'ok', 'response': result}

class SctResourceTerminateBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    reason: object

@bp.api_route('/{run_id}/resource/{resource_name}/terminate', methods=['POST'], name='api.client_api.sct_api.sct_resource_terminate', dependencies=[Depends(require_login)], response_model=None)
def sct_resource_terminate(request: Request, run_id: str, resource_name: str, *, body_data: SctResourceTerminateBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    result = SCTService.terminate_resource(run_id=run_id, resource_name=resource_name, reason=payload['reason'], request=request)
    return {'status': 'ok', 'response': result}

class SctResourceUpdateShardsBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    shards: object

@bp.api_route('/{run_id}/resource/{resource_name}/shards', methods=['POST'], name='api.client_api.sct_api.sct_resource_update_shards', dependencies=[Depends(require_login)], response_model=None)
def sct_resource_update_shards(request: Request, run_id: str, resource_name: str, *, body_data: SctResourceUpdateShardsBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    result = SCTService.update_resource_shards(run_id=run_id, resource_name=resource_name, new_shards=payload['shards'], request=request)
    return {'status': 'ok', 'response': result}

class SctResourceUpdateBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    update_data: object

@bp.api_route('/{run_id}/resource/{resource_name}/update', methods=['POST'], name='api.client_api.sct_api.sct_resource_update', dependencies=[Depends(require_login)], response_model=None)
def sct_resource_update(request: Request, run_id: str, resource_name: str, *, body_data: SctResourceUpdateBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    result = SCTService.update_resource(run_id=run_id, resource_name=resource_name, update_data=payload['update_data'], request=request)
    return {'status': 'ok', 'response': result}

class SctNemesisSubmitBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    nemesis: object

@bp.api_route('/{run_id}/nemesis/submit', methods=['POST'], name='api.client_api.sct_api.sct_nemesis_submit', dependencies=[Depends(require_login)], response_model=None)
def sct_nemesis_submit(request: Request, run_id: str, *, body_data: SctNemesisSubmitBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    result = SCTService.submit_nemesis(run_id=run_id, nemesis_details=payload['nemesis'], request=request)
    return {'status': 'ok', 'response': result}

@bp.api_route('/{run_id}/nemesis/get', methods=['GET', 'HEAD'], name='api.client_api.sct_api.sct_nemesis_get', dependencies=[Depends(require_login)], response_model=None)
def sct_nemesis_get(request: Request, run_id: str):
    result = SCTService.get_nemesis(run_id=run_id)
    return {'status': 'ok', 'response': result}

class SctNemesisFinalizeBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    nemesis: object

@bp.api_route('/{run_id}/nemesis/finalize', methods=['POST'], name='api.client_api.sct_api.sct_nemesis_finalize', dependencies=[Depends(require_login)], response_model=None)
def sct_nemesis_finalize(request: Request, run_id: str, *, body_data: SctNemesisFinalizeBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    result = SCTService.finalize_nemesis(run_id=run_id, nemesis_details=payload['nemesis'], request=request)
    return {'status': 'ok', 'response': result}

class SctEventsSubmitBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    events: object

@bp.api_route('/{run_id}/events/submit', methods=['POST'], name='api.client_api.sct_api.sct_events_submit', dependencies=[Depends(require_login)], response_model=None)
def sct_events_submit(request: Request, run_id: str, *, body_data: SctEventsSubmitBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    '\n        Legacy endpoint. Deprecated\n        Submit a structure of EventsBySeverity that will be saved\n        onto SCTTestRun\n    '
    payload = body_data
    result = SCTService.submit_events(run_id=run_id, events=payload['events'])
    return {'status': 'ok', 'response': result}

@bp.api_route('/{run_id}/events/get', methods=['GET', 'HEAD'], name='api.client_api.sct_api.sct_events_get', dependencies=[Depends(require_login)], response_model=None)
def sct_events_get(request: Request, run_id: str, *, query_limit: int | None=Query(100, alias='limit'), query_before: str | None=Query(None, alias='before'), query_after: str | None=Query(None, alias='after'), query_severity: list[str]=Query([], alias='severity')):
    query_limit = str(query_limit) if query_limit is not None else None
    validate_parameter(query_limit, int, 'query_limit')
    limit = int(query_limit)
    before = query_before
    after = query_after
    severities = query_severity
    result = SCTService.get_events(run_id=run_id, limit=limit, before=before, after=after, severities=severities)
    return {'status': 'ok', 'response': result}

@bp.api_route('/{run_id}/events/{severity}/get', methods=['GET', 'HEAD'], name='api.client_api.sct_api.sct_events_get_by_severity', dependencies=[Depends(require_login)], response_model=None)
def sct_events_get_by_severity(request: Request, run_id: str, severity: str, *, query_limit: int | None=Query(100, alias='limit'), query_before: str | None=Query(None, alias='before'), query_after: str | None=Query(None, alias='after')):
    query_limit = str(query_limit) if query_limit is not None else None
    validate_parameter(query_limit, int, 'query_limit')
    limit = int(query_limit)
    before = query_before
    after = query_after
    result = SCTService.get_events(run_id=run_id, limit=limit, before=before, after=after, severities=[SCTEventSeverity(severity)])
    return {'status': 'ok', 'response': result}

@bp.api_route('/{run_id}/events/{severity}/count', methods=['GET', 'HEAD'], name='api.client_api.sct_api.sct_events_count_by_severity', dependencies=[Depends(require_login)], response_model=None)
def sct_events_count_by_severity(request: Request, run_id: str, severity: str):
    result = SCTService.count_events_by_severity(run_id=run_id, severity=SCTEventSeverity(severity))
    return {'status': 'ok', 'response': result}

class SctEventSubmitBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    data: object

@bp.api_route('/{run_id}/event/submit', methods=['POST'], name='api.client_api.sct_api.sct_event_submit', dependencies=[Depends(require_login)], response_model=None)
def sct_event_submit(request: Request, run_id: str, *, body_data: SctEventSubmitBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    '\n        Submit an event or a collection of events\n    '
    payload = body_data
    event_data = payload['data']
    if isinstance(event_data, list):
        result = all([SCTService.submit_event(run_id=run_id, raw_event=e, request=request) for e in event_data])
    else:
        result = SCTService.submit_event(run_id=run_id, raw_event=event_data, request=request)
    return {'status': 'ok', 'response': result}

class SctGeminiResultsSubmitBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    gemini_data: object

@bp.api_route('/{run_id}/gemini/submit', methods=['POST'], name='api.client_api.sct_api.sct_gemini_results_submit', dependencies=[Depends(require_login)], response_model=None)
def sct_gemini_results_submit(request: Request, run_id: str, *, body_data: SctGeminiResultsSubmitBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    result = SCTService.submit_gemini_results(run_id=run_id, gemini_data=payload['gemini_data'], request=request)
    return {'status': 'ok', 'response': result}

class SctPerformanceResultsSubmitBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    performance_results: object

@bp.api_route('/{run_id}/performance/submit', methods=['POST'], name='api.client_api.sct_api.sct_performance_results_submit', dependencies=[Depends(require_login)], response_model=None)
def sct_performance_results_submit(request: Request, run_id: str, *, body_data: SctPerformanceResultsSubmitBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    result = SCTService.submit_performance_results(run_id=run_id, performance_results=payload['performance_results'], request=request)
    return {'status': 'ok', 'response': result}

@bp.api_route('/{run_id}/performance/history', methods=['GET', 'HEAD'], name='api.client_api.sct_api.sct_get_performance_history', dependencies=[Depends(require_login)], response_model=None)
def sct_get_performance_history(request: Request, run_id: str):
    result = SCTService.get_performance_history_for_test(run_id=run_id, request=request)
    return {'status': 'ok', 'response': result}

@bp.api_route('/release/{release_name:path}/kernels', methods=['GET', 'HEAD'], name='api.client_api.sct_api.sct_get_kernel_report', dependencies=[Depends(require_login)], response_model=None)
def sct_get_kernel_report(request: Request, release_name: str):
    result = SCTService.get_scylla_version_kernels_report(release_name=release_name)
    return {'status': 'ok', 'response': result}

class SctSubmitJunitReportBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    content: object
    file_name: object

@bp.api_route('/{run_id}/junit/submit', methods=['POST'], name='api.client_api.sct_api.sct_submit_junit_report', dependencies=[Depends(require_login)], response_model=None)
def sct_submit_junit_report(request: Request, run_id: str, *, body_data: SctSubmitJunitReportBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    result = SCTService.junit_submit(run_id, payload['file_name'], payload['content'])
    return {'status': 'ok', 'response': result}

class SctAddStressCmdBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    cmd: object
    loader_name: object
    log_name: object

@bp.api_route('/{run_id}/stress_cmd/submit', methods=['POST'], name='api.client_api.sct_api.sct_add_stress_cmd', dependencies=[Depends(require_login)], response_model=None)
def sct_add_stress_cmd(request: Request, run_id: str, *, body_data: SctAddStressCmdBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    result = SCTService.add_stress_command(run_id, cmd=payload['cmd'], ts=payload.get('ts', datetime.now(UTC).timestamp()), loader_name=payload['loader_name'], log_name=payload['log_name'], request=request)
    return {'status': 'ok', 'response': result}

@bp.api_route('/{run_id}/stress_cmd/get', methods=['GET', 'HEAD'], name='api.client_api.sct_api.sct_get_all_stress_cmds', dependencies=[Depends(require_login)], response_model=None)
def sct_get_all_stress_cmds(request: Request, run_id: str):
    result = SCTService.get_stress_commands(run_id)
    return {'status': 'ok', 'response': result}

@bp.api_route('/{run_id}/similar_events', methods=['GET', 'HEAD'], name='api.client_api.sct_api.sct_get_similar_events', dependencies=[Depends(require_login)], response_model=None)
def sct_get_similar_events(request: Request, run_id: str):
    result = SCTService.get_similar_events(run_id=run_id)
    return {'status': 'ok', 'response': result}

@bp.api_route('/{run_id}/event/similar', methods=['POST'], name='api.client_api.sct_api.sct_get_similar_events_realtime', dependencies=[Depends(require_login)], response_model=None)
def sct_get_similar_events_realtime(request: Request, run_id: str, *, body_data: object=Body(...)):
    validate_json_content(request)
    'Get similar events for a specific event using real-time vector search'
    payload = body_data
    severity = payload.get('severity')
    ts = payload.get('ts')
    limit = int(payload.get('limit', 100))
    err_message = ''
    if not severity and (not ts):
        err_message = 'Missing required parameters: severity and ts'
    elif not severity:
        err_message = 'Missing required parameter: severity'
    elif not ts:
        err_message = 'Missing required parameter: ts'
    if err_message:
        raise SCTServiceException(err_message)
    result = SCTService.get_similar_events_realtime(run_id=run_id, severity=severity, ts=ts, limit=limit, request=request)
    return {'status': 'ok', 'response': result}

class SctGetSimilarRunsInfoBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    run_ids: object

@bp.api_route('/similar_runs_info', methods=['POST'], name='api.client_api.sct_api.sct_get_similar_runs_info', dependencies=[Depends(require_login)], response_model=None)
def sct_get_similar_runs_info(request: Request, *, body_data: object=Body(None)):
    validate_json_content(request)
    'Get build IDs and issues for a list of run IDs'
    data = body_data
    if not data or 'run_ids' not in data:
        return JSONResponse({'status': 'error', 'response': 'Missing run_ids parameter'}, 400)
    run_ids = data['run_ids']
    if not isinstance(run_ids, list):
        return JSONResponse({'status': 'error', 'response': 'run_ids must be a list'}, 400)
    result = SCTService.get_similar_runs_info(run_ids=run_ids, request=request)
    return {'status': 'ok', 'response': result}
bp.routes.sort(key=lambda r: ('{path:path}' in getattr(r, 'path', ''), sum((1 for c in getattr(r, 'path', '') if c == '{')), -len(getattr(r, 'path', ''))))
