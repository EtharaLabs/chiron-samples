from uuid import UUID

from fastapi import APIRouter, Body, Query
from starlette.responses import Response

from argus.backend.models.web import ArgusUserView
from argus.backend.routing import READ_METHODS
from argus.backend.service.results_service import ResultsService
from argus.backend.service.user import api_login_required
from argus.backend.util.encoders import ArgusJSONResponse

bp = APIRouter(prefix="/widgets")


@bp.api_route("/summary/versioned_runs", methods=READ_METHODS,
              name="api.view_api.summary.get_versioned_runs", dependencies=[api_login_required()])
def get_versioned_runs(view_id: UUID = Query(...)) -> Response:
    view: ArgusUserView = ArgusUserView.get(id=view_id)
    service = ResultsService()
    versioned_runs = service.get_tests_by_version("scylla-server", view.tests)
    return ArgusJSONResponse({
        "status": "ok",
        "response": versioned_runs,
    })


@bp.post("/summary/runs_results", name="api.view_api.summary.get_runs_results",
         dependencies=[api_login_required()])
def get_runs_results(versioned_runs: dict = Body(...)) -> Response:
    service = ResultsService()
    response = {}
    for test_id, test_methods in versioned_runs.items():
        response[test_id] = {}
        for method, run in test_methods.items():
            response[test_id][method] = {}
            run_id = run['run_id']
            response[test_id][method][run_id] = service.get_run_results(UUID(test_id), UUID(run_id), key_metrics=[
                "P99 read", "P99 write", "duration", "Throughput write", "Throughput read", "allocs_per_op",
                "cpu_cycles_per_op", "instructions_per_op", "logallocs_per_op"])
    return ArgusJSONResponse({
        "status": "ok",
        "response": response,
    })
