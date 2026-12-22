from fastapi import APIRouter, Body, Request
from starlette.responses import Response

from argus.backend.controller.replay_api import bp as replay_bp
from argus.backend.controller.ssh_api import bp as ssh_bp
from argus.backend.plugins.loader import AVAILABLE_PLUGINS
from argus.backend.responses import HTML_MEDIA_TYPE
from argus.backend.routing import READ_METHODS, attach
from argus.backend.service.client_service import ClientService
from argus.backend.service.email_service import EmailService
from argus.backend.service.testrun import TestRunService
from argus.backend.service.user import api_login_required
from argus.backend.util.common import optional_payload
from argus.backend.util.encoders import ArgusJSONResponse

bp = APIRouter(prefix="/client")


@bp.api_route("/testrun/{run_id}/info", methods=READ_METHODS,
              name="api.client_api.get_run_info", dependencies=[api_login_required()])
def get_run_info(run_id: str) -> Response:
    result = ClientService().get_run_info(run_id=run_id)
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/testrun/pytest/result/submit", name="api.client_api.submit_pytest_result",
         dependencies=[api_login_required()])
def submit_pytest_result(payload: dict = Body(...)) -> Response:
    result = ClientService().submit_pytest_result(request_data=payload)
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/testrun/pytest/{test_name}/stats/{field_name}/{aggr_function}",
              methods=READ_METHODS, name="api.client_api.get_pytest_test_field_stats",
              dependencies=[api_login_required()])
def get_pytest_test_field_stats(request: Request, test_name: str, field_name: str, aggr_function: str) -> Response:
    """
        Method: GET
        Params:
            test_name: name of a pytest unit, for example "sample.py::TestSample::test_sampe"
            field_name: a field inside PytestResultTable that supports aggregation, e.g. duration
            aggr_function: Supported: avg, count, min, max - which function to use for the aggregate
    """
    result = TestRunService().get_pytest_test_field_stats(
        test_name=test_name, field_name=field_name, aggr_function=aggr_function,
        query=dict(request.query_params))

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/testrun/report/email", name="api.client_api.send_email_report",
         dependencies=[api_login_required()])
def send_email_report(payload: dict = Body(...)) -> Response:
    result = EmailService().send_report(request_data=payload)
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/testrun/report", name="api.client_api.render_email_report",
         dependencies=[api_login_required()])
def render_email_report(payload: dict = Body(...)) -> Response:
    result = EmailService().display_report(request_data=payload)
    return Response(result, media_type=HTML_MEDIA_TYPE)


@bp.post("/testrun/{run_type}/submit", name="api.client_api.submit_run",
         dependencies=[api_login_required()])
def submit_run(run_type: str, payload: dict = Body(...)) -> Response:
    result = ClientService().submit_run(run_type=run_type, request_data=payload)
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/testrun/{run_type}/{run_id}/get", methods=READ_METHODS,
              name="api.client_api.get_run", dependencies=[api_login_required()])
def get_run(run_type: str, run_id: str) -> Response:
    result = ClientService().get_run(run_type=run_type, run_id=run_id)
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/testrun/{run_type}/{run_id}/heartbeat", name="api.client_api.run_heartbeat",
         dependencies=[api_login_required()])
def run_heartbeat(run_type: str, run_id: str) -> Response:
    result = ClientService().heartbeat(run_type=run_type, run_id=run_id)
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/testrun/{run_type}/{run_id}/get_status", methods=READ_METHODS,
              name="api.client_api.run_get_status", dependencies=[api_login_required()])
def run_get_status(run_type: str, run_id: str) -> Response:
    result = ClientService().get_run_status(run_type=run_type, run_id=run_id)
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/testrun/{run_type}/{run_id}/set_status", name="api.client_api.run_set_status",
         dependencies=[api_login_required()])
def run_set_status(run_type: str, run_id: str, payload: dict = Body(...)) -> Response:
    result = ClientService().update_run_status(
        run_type=run_type, run_id=run_id, new_status=payload["new_status"])
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/testrun/{run_type}/{run_id}/update_product_version",
         name="api.client_api.run_update_product_version", dependencies=[api_login_required()])
def run_update_product_version(run_type: str, run_id: str, payload: dict = Body(...)) -> Response:
    result = ClientService().submit_product_version(
        run_type=run_type, run_id=run_id, version=payload["product_version"])
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/testrun/{run_type}/{run_id}/logs/submit", name="api.client_api.run_submit_logs",
         dependencies=[api_login_required()])
def run_submit_logs(run_type: str, run_id: str, payload: dict = Body(...)) -> Response:
    result = ClientService().submit_logs(run_type=run_type, run_id=run_id, logs=payload["logs"])
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/testrun/{run_type}/{run_id}/finalize", name="api.client_api.run_finalize",
         dependencies=[api_login_required()])
async def run_finalize(request: Request, run_type: str, run_id: str) -> Response:
    # The finalize call carries a body only when the client has something to
    # report, so anything that is not a JSON body reads as no body at all.
    payload = await optional_payload(request)
    result = ClientService().finish_run(run_type=run_type, run_id=run_id, payload=payload)
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/testrun/{run_type}/{run_id}/submit_results", name="api.client_api.submit_results",
         dependencies=[api_login_required()])
def submit_results(run_type: str, run_id: str, payload: dict = Body(...)) -> Response:
    return ArgusJSONResponse(
        ClientService().submit_results(run_type=run_type, run_id=run_id, results=payload))


@bp.post("/{run_id}/config/submit", name="api.client_api.submit_run_config",
         dependencies=[api_login_required()])
def submit_run_config(run_id: str, payload: dict = Body(...)) -> Response:
    result = ClientService().submit_config(
        run_id, config_name=payload["name"], config_content=payload["content"])
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/{run_id}/config/all", methods=READ_METHODS,
              name="api.client_api.get_all_run_configs", dependencies=[api_login_required()])
def get_all_run_configs(run_id: str) -> Response:
    result = ClientService().get_all_configs(run_id)
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


attach(bp, ssh_bp)
attach(bp, replay_bp)
for plugin in AVAILABLE_PLUGINS.values():
    if plugin.controller:
        attach(bp, plugin.controller)
