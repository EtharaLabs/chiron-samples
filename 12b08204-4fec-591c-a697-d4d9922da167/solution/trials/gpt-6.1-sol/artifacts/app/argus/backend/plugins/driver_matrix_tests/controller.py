from pydantic import BaseModel, ConfigDict
from argus.backend.http import validate_json_content
from fastapi import APIRouter, Request, Query, Body, Depends
from argus.backend.util.config import Config
from argus.backend.http import require_login
import logging
from argus.backend.error_handlers import handle_api_exception
from argus.backend.plugins.driver_matrix_tests.raw_types import DriverMatrixSubmitEnvRequest, DriverMatrixSubmitFailureRequest, DriverMatrixSubmitResultRequest
from argus.backend.plugins.driver_matrix_tests.service import DriverMatrixService
from argus.backend.http import ArgusRoute
bp = APIRouter(route_class=ArgusRoute, prefix='/driver_matrix')

@bp.api_route('/test_report', methods=['GET', 'HEAD'], name='api.client_api.driver_matrix_api.driver_matrix_test_report', dependencies=[Depends(require_login)], response_model=None)
def driver_matrix_test_report(request: Request, *, query_buildId: str | None=Query(..., alias='buildId')):
    build_id = query_buildId
    if not build_id:
        raise Exception('No build id provided')
    result = DriverMatrixService().tested_versions_report(build_id=build_id)
    return {'status': 'ok', 'response': result}

@bp.api_route('/result/submit', methods=['POST'], name='api.client_api.driver_matrix_api.submit_result', dependencies=[Depends(require_login)], response_model=None)
def submit_result(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = body_data
    request_data = DriverMatrixSubmitResultRequest(**payload)
    result = DriverMatrixService().submit_driver_result(driver_name=request_data.driver_name, driver_type=request_data.driver_type, run_id=request_data.run_id, raw_xml=request_data.raw_xml)
    return {'status': 'ok', 'response': result}

@bp.api_route('/result/fail', methods=['POST'], name='api.client_api.driver_matrix_api.submit_failure', dependencies=[Depends(require_login)], response_model=None)
def submit_failure(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = body_data
    request_data = DriverMatrixSubmitFailureRequest(**payload)
    result = DriverMatrixService().submit_driver_failure(driver_name=request_data.driver_name, driver_type=request_data.driver_type, run_id=request_data.run_id, failure_reason=request_data.failure_reason)
    return {'status': 'ok', 'response': result}

@bp.api_route('/env/submit', methods=['POST'], name='api.client_api.driver_matrix_api.submit_env', dependencies=[Depends(require_login)], response_model=None)
def submit_env(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = body_data
    request_data = DriverMatrixSubmitEnvRequest(**payload)
    result = DriverMatrixService().submit_env_info(run_id=request_data.run_id, raw_env=request_data.raw_env)
    return {'status': 'ok', 'response': result}
bp.routes.sort(key=lambda r: ('{path:path}' in getattr(r, 'path', ''), sum((1 for c in getattr(r, 'path', '') if c == '{')), -len(getattr(r, 'path', ''))))
