from uuid import UUID

from fastapi import APIRouter, Depends, Query
from starlette.responses import Response

from argus.backend.routing import READ_METHODS
from argus.backend.service.user import api_login_required
from argus.backend.service.views_widgets.pytest import PytestViewService
from argus.backend.util.encoders import ArgusJSONResponse

bp = APIRouter(prefix="/widgets")


def result_filters(
    test: str | None = Query(None),
    limit: int = Query(500),
    before: str | None = Query(None),
    after: str | None = Query(None),
    enabled_statuses: list[str] = Query(default=[], alias="status[]"),
    query: str | None = Query(None),
    filters: list[str] = Query(default=[], alias="filters[]"),
    markers: list[str] = Query(default=[], alias="markers[]"),
) -> dict:
    """The filters every pytest result listing narrows its rows by."""
    return {
        "test": test,
        "limit": limit,
        "before": before,
        "after": after,
        "enabled_statuses": list(enabled_statuses),
        "query": query,
        "filters": list(filters),
        "markers": list(markers),
    }


RESULT_FILTERS = Depends(result_filters)


@bp.api_route("/pytest/view", methods=READ_METHODS,
              name="api.view_api.pytest.get_versioned_runs", dependencies=[api_login_required()])
def get_versioned_runs() -> Response:
    PytestViewService()
    return ArgusJSONResponse({
        "status": "ok",
        "response": 0,
    })


@bp.api_route("/pytest/release/{release_id}/results", methods=READ_METHODS,
              name="api.view_api.pytest.get_release_pytest_results",
              dependencies=[api_login_required()])
def get_release_pytest_results(release_id: UUID, result_filter: dict = RESULT_FILTERS) -> Response:
    service = PytestViewService()
    res = service.release_results(release_id, **result_filter)

    return ArgusJSONResponse({
        "status": "ok",
        "response": res
    })


@bp.api_route("/pytest/view/{view_id}/results", methods=READ_METHODS,
              name="api.view_api.pytest.get_view_pytest_results",
              dependencies=[api_login_required()])
def get_view_pytest_results(view_id: str, result_filter: dict = RESULT_FILTERS) -> Response:
    service = PytestViewService()
    res = service.view_results(view_id, **result_filter)
    return ArgusJSONResponse({
        "status": "ok",
        "response": res
    })


@bp.api_route("/pytest/results", methods=READ_METHODS,
              name="api.view_api.pytest.get_pytest_results", dependencies=[api_login_required()])
def get_pytest_results(result_filter: dict = RESULT_FILTERS) -> Response:
    service = PytestViewService()
    res = service.result_filter(**result_filter)
    return ArgusJSONResponse({
        "status": "ok",
        "response": res
    })


@bp.api_route("/pytest/{test_name:path}/{id}/fields", methods=READ_METHODS,
              name="api.view_api.pytest.get_user_fields_for_test",
              dependencies=[api_login_required()])
def get_user_fields_for_test(test_name: str, id: str) -> Response:
    service = PytestViewService()
    res = service.get_user_fields_for_result(test_name, id)
    return ArgusJSONResponse({
        "status": "ok",
        "response": res
    })
