from datetime import UTC, datetime

from fastapi import APIRouter, Body, Query
from starlette.responses import Response

from argus.backend.plugins.sct.service import SCTService, SCTServiceException
from argus.backend.plugins.sct.testrun import SCTEventSeverity
from argus.backend.routing import READ_METHODS
from argus.backend.service.user import api_login_required
from argus.backend.util.encoders import ArgusJSONResponse

bp = APIRouter(prefix="/sct")


@bp.api_route("/release/{release_name:path}/kernels", methods=READ_METHODS,
              name="api.client_api.sct_api.sct_get_kernel_report",
              dependencies=[api_login_required()])
def sct_get_kernel_report(release_name: str) -> Response:
    result = SCTService.get_scylla_version_kernels_report(release_name=release_name)
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/similar_runs_info", name="api.client_api.sct_api.sct_get_similar_runs_info",
         dependencies=[api_login_required()])
def sct_get_similar_runs_info(data: dict = Body(...)) -> Response:
    """Get build IDs and issues for a list of run IDs"""
    if not data or "run_ids" not in data:
        return ArgusJSONResponse({
            "status": "error",
            "response": "Missing run_ids parameter"
        }, status_code=400)

    run_ids = data["run_ids"]
    if not isinstance(run_ids, list):
        return ArgusJSONResponse({
            "status": "error",
            "response": "run_ids must be a list"
        }, status_code=400)

    result = SCTService.get_similar_runs_info(run_ids=run_ids)
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/{run_id}/packages/submit", name="api.client_api.sct_api.sct_submit_packages",
         dependencies=[api_login_required()])
def sct_submit_packages(run_id: str, payload: dict = Body(...)) -> Response:
    result = SCTService.submit_packages(run_id=run_id, packages=payload["packages"])
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/{run_id}/screenshots/submit", name="api.client_api.sct_api.sct_submit_screenshots",
         dependencies=[api_login_required()])
def sct_submit_screenshots(run_id: str, payload: dict = Body(...)) -> Response:
    result = SCTService.submit_screenshots(
        run_id=run_id, screenshot_links=payload["screenshot_links"])
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/{run_id}/sct_runner/set", name="api.client_api.sct_api.sct_set_runner",
         dependencies=[api_login_required()])
def sct_set_runner(run_id: str, payload: dict = Body(...)) -> Response:
    result = SCTService.set_sct_runner(
        run_id=run_id,
        public_ip=payload["public_ip"],
        private_ip=payload["private_ip"],
        region=payload["region"],
        backend=payload["backend"],
        name=payload.get("name")
    )
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/{run_id}/resource/all", methods=READ_METHODS,
              name="api.client_api.sct_api.sct_resource_all", dependencies=[api_login_required()])
def sct_resource_all(run_id: str) -> Response:
    result = SCTService.get_resources(run_id=run_id)
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/{run_id}/resource/create", name="api.client_api.sct_api.sct_resource_create",
         dependencies=[api_login_required()])
def sct_resource_create(run_id: str, payload: dict = Body(...)) -> Response:
    result = SCTService.create_resource(run_id=run_id, resource_details=payload["resource"])
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/{run_id}/resource/{name}/get", methods=READ_METHODS,
              name="api.client_api.sct_api.sct_resource_get", dependencies=[api_login_required()])
def sct_resource_get(run_id: str, name: str) -> Response:
    result = SCTService.get_resource(run_id=run_id, name=name)
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/{run_id}/resource/{resource_name}/terminate",
         name="api.client_api.sct_api.sct_resource_terminate",
         dependencies=[api_login_required()])
def sct_resource_terminate(run_id: str, resource_name: str, payload: dict = Body(...)) -> Response:
    result = SCTService.terminate_resource(
        run_id=run_id, resource_name=resource_name, reason=payload["reason"])
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/{run_id}/resource/{resource_name}/shards",
         name="api.client_api.sct_api.sct_resource_update_shards",
         dependencies=[api_login_required()])
def sct_resource_update_shards(run_id: str, resource_name: str, payload: dict = Body(...)) -> Response:
    result = SCTService.update_resource_shards(
        run_id=run_id, resource_name=resource_name, new_shards=payload["shards"])
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/{run_id}/resource/{resource_name}/update",
         name="api.client_api.sct_api.sct_resource_update", dependencies=[api_login_required()])
def sct_resource_update(run_id: str, resource_name: str, payload: dict = Body(...)) -> Response:
    result = SCTService.update_resource(
        run_id=run_id, resource_name=resource_name, update_data=payload["update_data"])
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/{run_id}/nemesis/submit", name="api.client_api.sct_api.sct_nemesis_submit",
         dependencies=[api_login_required()])
def sct_nemesis_submit(run_id: str, payload: dict = Body(...)) -> Response:
    result = SCTService.submit_nemesis(run_id=run_id, nemesis_details=payload["nemesis"])
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/{run_id}/nemesis/get", methods=READ_METHODS,
              name="api.client_api.sct_api.sct_nemesis_get", dependencies=[api_login_required()])
def sct_nemesis_get(run_id: str) -> Response:
    result = SCTService.get_nemesis(run_id=run_id)
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/{run_id}/nemesis/finalize", name="api.client_api.sct_api.sct_nemesis_finalize",
         dependencies=[api_login_required()])
def sct_nemesis_finalize(run_id: str, payload: dict = Body(...)) -> Response:
    result = SCTService.finalize_nemesis(run_id=run_id, nemesis_details=payload["nemesis"])
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/{run_id}/events/submit", name="api.client_api.sct_api.sct_events_submit",
         dependencies=[api_login_required()])
def sct_events_submit(run_id: str, payload: dict = Body(...)) -> Response:
    """
        Legacy endpoint. Deprecated
        Submit a structure of EventsBySeverity that will be saved
        onto SCTTestRun
    """
    result = SCTService.submit_events(run_id=run_id, events=payload["events"])
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/{run_id}/events/get", methods=READ_METHODS,
              name="api.client_api.sct_api.sct_events_get", dependencies=[api_login_required()])
def sct_events_get(
    run_id: str,
    limit: int = Query(100),
    before: str | None = Query(None),
    after: str | None = Query(None),
    severities: list[str] = Query(default=[], alias="severity"),
) -> Response:
    result = SCTService.get_events(run_id=run_id, limit=limit, before=before, after=after,
                                  severities=list(severities))
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/{run_id}/events/{severity}/get", methods=READ_METHODS,
              name="api.client_api.sct_api.sct_events_get_by_severity",
              dependencies=[api_login_required()])
def sct_events_get_by_severity(
    run_id: str,
    severity: str,
    limit: int = Query(100),
    before: str | None = Query(None),
    after: str | None = Query(None),
) -> Response:
    result = SCTService.get_events(run_id=run_id, limit=limit, before=before, after=after,
                                  severities=[SCTEventSeverity(severity)])
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/{run_id}/events/{severity}/count", methods=READ_METHODS,
              name="api.client_api.sct_api.sct_events_count_by_severity",
              dependencies=[api_login_required()])
def sct_events_count_by_severity(run_id: str, severity: str) -> Response:
    result = SCTService.count_events_by_severity(
        run_id=run_id, severity=SCTEventSeverity(severity))
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/{run_id}/event/submit", name="api.client_api.sct_api.sct_event_submit",
         dependencies=[api_login_required()])
def sct_event_submit(run_id: str, payload: dict = Body(...)) -> Response:
    """
        Submit an event or a collection of events
    """
    event_data = payload["data"]
    if isinstance(event_data, list):
        result = all([SCTService.submit_event(run_id=run_id, raw_event=e) for e in event_data])
    else:
        result = SCTService.submit_event(run_id=run_id, raw_event=event_data)
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/{run_id}/event/similar", name="api.client_api.sct_api.sct_get_similar_events_realtime",
         dependencies=[api_login_required()])
def sct_get_similar_events_realtime(run_id: str, payload: dict = Body(...)) -> Response:
    """Get similar events for a specific event using real-time vector search"""
    severity = payload.get("severity")
    ts = payload.get("ts")
    limit = int(payload.get("limit", 100))

    err_message = ""
    if not severity and not ts:
        err_message = "Missing required parameters: severity and ts"
    elif not severity:
        err_message = "Missing required parameter: severity"
    elif not ts:
        err_message = "Missing required parameter: ts"
    if err_message:
        raise SCTServiceException(err_message)

    result = SCTService.get_similar_events_realtime(
        run_id=run_id,
        severity=severity,
        ts=ts,
        limit=limit
    )
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/{run_id}/gemini/submit", name="api.client_api.sct_api.sct_gemini_results_submit",
         dependencies=[api_login_required()])
def sct_gemini_results_submit(run_id: str, payload: dict = Body(...)) -> Response:
    result = SCTService.submit_gemini_results(run_id=run_id, gemini_data=payload["gemini_data"])
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/{run_id}/performance/submit",
         name="api.client_api.sct_api.sct_performance_results_submit",
         dependencies=[api_login_required()])
def sct_performance_results_submit(run_id: str, payload: dict = Body(...)) -> Response:
    result = SCTService.submit_performance_results(
        run_id=run_id, performance_results=payload["performance_results"])
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/{run_id}/performance/history", methods=READ_METHODS,
              name="api.client_api.sct_api.sct_get_performance_history",
              dependencies=[api_login_required()])
def sct_get_performance_history(run_id: str) -> Response:
    result = SCTService.get_performance_history_for_test(run_id=run_id)
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/{run_id}/junit/submit", name="api.client_api.sct_api.sct_submit_junit_report",
         dependencies=[api_login_required()])
def sct_submit_junit_report(run_id: str, payload: dict = Body(...)) -> Response:
    result = SCTService.junit_submit(run_id, payload["file_name"], payload["content"])
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/{run_id}/stress_cmd/submit", name="api.client_api.sct_api.sct_add_stress_cmd",
         dependencies=[api_login_required()])
def sct_add_stress_cmd(run_id: str, payload: dict = Body(...)) -> Response:
    result = SCTService.add_stress_command(
        run_id, cmd=payload["cmd"], ts=payload.get("ts", datetime.now(UTC).timestamp()),
        loader_name=payload["loader_name"], log_name=payload["log_name"])
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/{run_id}/stress_cmd/get", methods=READ_METHODS,
              name="api.client_api.sct_api.sct_get_all_stress_cmds",
              dependencies=[api_login_required()])
def sct_get_all_stress_cmds(run_id: str) -> Response:
    result = SCTService.get_stress_commands(run_id)
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/{run_id}/similar_events", methods=READ_METHODS,
              name="api.client_api.sct_api.sct_get_similar_events",
              dependencies=[api_login_required()])
def sct_get_similar_events(run_id: str) -> Response:
    result = SCTService.get_similar_events(run_id=run_id)
    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })
