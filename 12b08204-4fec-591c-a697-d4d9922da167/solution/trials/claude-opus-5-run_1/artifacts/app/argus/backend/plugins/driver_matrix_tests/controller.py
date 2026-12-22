from fastapi import APIRouter, Body, Query
from starlette.responses import Response

from argus.backend.plugins.driver_matrix_tests.raw_types import (
    DriverMatrixSubmitEnvRequest,
    DriverMatrixSubmitFailureRequest,
    DriverMatrixSubmitResultRequest,
)
from argus.backend.plugins.driver_matrix_tests.service import DriverMatrixService
from argus.backend.routing import READ_METHODS
from argus.backend.service.user import api_login_required
from argus.backend.util.encoders import ArgusJSONResponse

bp = APIRouter(prefix="/driver_matrix")


@bp.api_route("/test_report", methods=READ_METHODS,
              name="api.client_api.driver_matrix_api.driver_matrix_test_report",
              dependencies=[api_login_required()])
def driver_matrix_test_report(buildId: str = Query("")) -> Response:
    if not buildId:
        raise Exception("No build id provided")

    result = DriverMatrixService().tested_versions_report(build_id=buildId)
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/result/submit", name="api.client_api.driver_matrix_api.submit_result",
         dependencies=[api_login_required()])
def submit_result(payload: dict = Body(...)) -> Response:
    request_data = DriverMatrixSubmitResultRequest(**payload)

    result = DriverMatrixService().submit_driver_result(
        driver_name=request_data.driver_name, driver_type=request_data.driver_type,
        run_id=request_data.run_id, raw_xml=request_data.raw_xml)
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/result/fail", name="api.client_api.driver_matrix_api.submit_failure",
         dependencies=[api_login_required()])
def submit_failure(payload: dict = Body(...)) -> Response:
    request_data = DriverMatrixSubmitFailureRequest(**payload)

    result = DriverMatrixService().submit_driver_failure(
        driver_name=request_data.driver_name, driver_type=request_data.driver_type,
        run_id=request_data.run_id, failure_reason=request_data.failure_reason)
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/env/submit", name="api.client_api.driver_matrix_api.submit_env",
         dependencies=[api_login_required()])
def submit_env(payload: dict = Body(...)) -> Response:
    request_data = DriverMatrixSubmitEnvRequest(**payload)

    result = DriverMatrixService().submit_env_info(
        run_id=request_data.run_id, raw_env=request_data.raw_env)
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })
