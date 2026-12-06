from pydantic import BaseModel, ConfigDict
from argus.backend.http import validate_json_content
from fastapi import APIRouter, Request, Body, Depends
from argus.backend.util.config import Config
from argus.backend.http import require_login
import logging
from argus.backend.error_handlers import handle_api_exception
from argus.backend.service.email_service import EmailService
from argus.backend.service.testrun import TestRunService
from argus.backend.service.client_service import ClientService
from argus.backend.plugins.loader import AVAILABLE_PLUGINS
from argus.backend.controller.ssh_api import bp as ssh_bp
from argus.backend.controller.replay_api import bp as replay_bp
from argus.backend.http import ArgusRoute
bp = APIRouter(route_class=ArgusRoute, prefix='/client')
bp.include_router(ssh_bp)
bp.include_router(replay_bp)
for plugin in AVAILABLE_PLUGINS.values():
    if plugin.controller:
        bp.include_router(plugin.controller)

@bp.api_route('/testrun/{run_id}/info', methods=['GET', 'HEAD'], name='api.client_api.get_run_info', dependencies=[Depends(require_login)], response_model=None)
def get_run_info(request: Request, run_id: str):
    result = ClientService().get_run_info(run_id=run_id)
    return {'status': 'ok', 'response': result}

@bp.api_route('/testrun/{run_type}/submit', methods=['POST'], name='api.client_api.submit_run', dependencies=[Depends(require_login)], response_model=None)
def submit_run(request: Request, run_type: str, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = body_data
    result = ClientService().submit_run(run_type=run_type, request_data=payload, request=request)
    return {'status': 'ok', 'response': result}

@bp.api_route('/testrun/{run_type}/{run_id}/get', methods=['GET', 'HEAD'], name='api.client_api.get_run', dependencies=[Depends(require_login)], response_model=None)
def get_run(request: Request, run_type: str, run_id: str):
    result = ClientService().get_run(run_type=run_type, run_id=run_id)
    return {'status': 'ok', 'response': result}

@bp.api_route('/testrun/{run_type}/{run_id}/heartbeat', methods=['POST'], name='api.client_api.run_heartbeat', dependencies=[Depends(require_login)], response_model=None)
def run_heartbeat(request: Request, run_type: str, run_id: str):
    result = ClientService().heartbeat(run_type=run_type, run_id=run_id)
    return {'status': 'ok', 'response': result}

@bp.api_route('/testrun/{run_type}/{run_id}/get_status', methods=['GET', 'HEAD'], name='api.client_api.run_get_status', dependencies=[Depends(require_login)], response_model=None)
def run_get_status(request: Request, run_type: str, run_id: str):
    result = ClientService().get_run_status(run_type=run_type, run_id=run_id)
    return {'status': 'ok', 'response': result}

class RunSetStatusBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    new_status: object

@bp.api_route('/testrun/{run_type}/{run_id}/set_status', methods=['POST'], name='api.client_api.run_set_status', dependencies=[Depends(require_login)], response_model=None)
def run_set_status(request: Request, run_type: str, run_id: str, *, body_data: RunSetStatusBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    result = ClientService().update_run_status(run_type=run_type, run_id=run_id, new_status=payload['new_status'])
    return {'status': 'ok', 'response': result}

class RunUpdateProductVersionBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    product_version: object

@bp.api_route('/testrun/{run_type}/{run_id}/update_product_version', methods=['POST'], name='api.client_api.run_update_product_version', dependencies=[Depends(require_login)], response_model=None)
def run_update_product_version(request: Request, run_type: str, run_id: str, *, body_data: RunUpdateProductVersionBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    result = ClientService().submit_product_version(run_type=run_type, run_id=run_id, version=payload['product_version'], request=request)
    return {'status': 'ok', 'response': result}

class RunSubmitLogsBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    logs: object

@bp.api_route('/testrun/{run_type}/{run_id}/logs/submit', methods=['POST'], name='api.client_api.run_submit_logs', dependencies=[Depends(require_login)], response_model=None)
def run_submit_logs(request: Request, run_type: str, run_id: str, *, body_data: RunSubmitLogsBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    result = ClientService().submit_logs(run_type=run_type, run_id=run_id, logs=payload['logs'])
    return {'status': 'ok', 'response': result}

class SubmitRunConfigBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    content: object
    name: object

@bp.api_route('/{run_id}/config/submit', methods=['POST'], name='api.client_api.submit_run_config', dependencies=[Depends(require_login)], response_model=None)
def submit_run_config(request: Request, run_id: str, *, body_data: SubmitRunConfigBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    result = ClientService().submit_config(run_id, config_name=payload['name'], config_content=payload['content'])
    return {'status': 'ok', 'response': result}

@bp.api_route('/{run_id}/config/all', methods=['GET', 'HEAD'], name='api.client_api.get_all_run_configs', dependencies=[Depends(require_login)], response_model=None)
def get_all_run_configs(request: Request, run_id: str):
    result = ClientService().get_all_configs(run_id)
    return {'status': 'ok', 'response': result}

@bp.api_route('/testrun/{run_type}/{run_id}/finalize', methods=['POST'], name='api.client_api.run_finalize', dependencies=[Depends(require_login)], response_model=None)
def run_finalize(request: Request, run_type: str, run_id: str, *, body_data: object=Body(None)):
    try:
        payload = body_data
    except Exception:
        payload = None
    result = ClientService().finish_run(run_type=run_type, run_id=run_id, payload=payload, request=request)
    return {'status': 'ok', 'response': result}

@bp.api_route('/testrun/{run_type}/{run_id}/submit_results', methods=['POST'], name='api.client_api.submit_results', dependencies=[Depends(require_login)], response_model=None)
def submit_results(request: Request, run_type: str, run_id: str, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = body_data
    return ClientService().submit_results(run_type=run_type, run_id=run_id, results=payload, request=request)

@bp.api_route('/testrun/pytest/result/submit', methods=['POST'], name='api.client_api.submit_pytest_result', dependencies=[Depends(require_login)], response_model=None)
def submit_pytest_result(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = body_data
    result = ClientService().submit_pytest_result(request_data=payload, request=request)
    return {'status': 'ok', 'response': result}

@bp.api_route('/testrun/pytest/{test_name}/stats/{field_name}/{aggr_function}', methods=['GET', 'HEAD'], name='api.client_api.get_pytest_test_field_stats', dependencies=[Depends(require_login)], response_model=None)
def get_pytest_test_field_stats(request: Request, test_name: str, field_name: str, aggr_function: str):
    """
        Method: GET
        Params:
            test_name: name of a pytest unit, for example "sample.py::TestSample::test_sampe"
            field_name: a field inside PytestResultTable that supports aggregation, e.g. duration
            aggr_function: Supported: avg, count, min, max - which function to use for the aggregate
    """
    result = TestRunService().get_pytest_test_field_stats(test_name=test_name, field_name=field_name, aggr_function=aggr_function, query=dict(request.query_params), request=request)
    return {'status': 'ok', 'response': result}

@bp.api_route('/testrun/report/email', methods=['POST'], name='api.client_api.send_email_report', dependencies=[Depends(require_login)], response_model=None)
def send_email_report(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = body_data
    result = EmailService().send_report(request_data=payload, request=request)
    return {'status': 'ok', 'response': result}

@bp.api_route('/testrun/report', methods=['POST'], name='api.client_api.render_email_report', dependencies=[Depends(require_login)], response_model=None)
def render_email_report(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = body_data
    result = EmailService().display_report(request_data=payload, request=request)
    return result
bp.routes.sort(key=lambda r: ('{path:path}' in getattr(r, 'path', ''), sum((1 for c in getattr(r, 'path', '') if c == '{')), -len(getattr(r, 'path', ''))))
