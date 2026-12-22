import logging
from uuid import UUID

from coodie.exceptions import DocumentNotFound
from fastapi import APIRouter, Body, Query, Request
from starlette.responses import Response

from argus.backend.error_handlers import NotFound
from argus.backend.models.web import ArgusTest
from argus.backend.responses import redirect
from argus.backend.routing import READ_METHODS
from argus.backend.service.issue_service import IssueService
from argus.backend.service.jenkins_service import JenkinsService
from argus.backend.service.results_service import ResultsService
from argus.backend.service.testrun import TestRunService
from argus.backend.service.user import api_login_required
from argus.backend.util.encoders import ArgusJSONResponse
from argus.common.enums import TestInvestigationStatus, TestStatus

bp = APIRouter()
LOGGER = logging.getLogger(__name__)


@bp.api_route("/test/{test_id}/runs", methods=READ_METHODS,
              name="api.testrun_api.get_runs_for_test", dependencies=[api_login_required()])
def get_runs_for_test(
    test_id: UUID,
    limit: int | None = Query(None),
    before: str | None = Query(None),
    after: str | None = Query(None),
    full: str | None = Query(None),
    additional_runs: list[UUID] = Query(default=[], alias="additionalRuns[]"),
) -> Response:
    """
        Fetch test runs for a test using test id.
        This endpoint accepts the following query parameters
        limit (int) - How many runs from a partition to fetch
        before (float) - Timestamp to filter for runs submitted before it
        after (float) - Timestamp to filter for runs submitted after it
        full (str) - Any value here (for API usage purposes, '1') returns
                    the complete object instead of just meta fields
    """
    service = TestRunService()

    runs = service.get_runs_by_test_id(
        test_id=test_id, additional_runs=list(additional_runs), limit=limit if limit else 10,
        full=bool(full), before=before, after=after)

    return ArgusJSONResponse({
        "status": "ok",
        "response": runs
    })


@bp.api_route("/run/{run_id}/type", methods=READ_METHODS,
              name="api.testrun_api.get_type_for_run", dependencies=[api_login_required()])
def get_type_for_run(run_id: str) -> Response:
    service = TestRunService()
    run_type = service.get_test_type_for_run(run_id)

    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "run_type": run_type,
        }
    })


@bp.api_route("/run/{run_id}/activity", methods=READ_METHODS,
              name="api.testrun_api.test_run_activity", dependencies=[api_login_required()])
def test_run_activity(run_id: UUID) -> Response:
    service = TestRunService()
    activity = service.get_run_events(run_id=run_id)

    return ArgusJSONResponse({
        "status": "ok",
        "response": activity
    })


@bp.api_route("/run/{run_id}/comments", methods=READ_METHODS,
              name="api.testrun_api.get_testrun_comments", dependencies=[api_login_required()])
def get_testrun_comments(run_id: UUID) -> Response:
    service = TestRunService()
    comments = service.get_run_comments(
        run_id=run_id
    )

    return ArgusJSONResponse({
        "status": "ok",
        "response": comments
    })


@bp.api_route("/run/{run_id}/pytest/results", methods=READ_METHODS,
              name="api.testrun_api.get_testrun_pytest_results",
              dependencies=[api_login_required()])
def get_testrun_pytest_results(run_id: UUID) -> Response:
    service = TestRunService()
    res = service.get_pytest_run_results(
        run_id=run_id
    )

    return ArgusJSONResponse({
        "status": "ok",
        "response": res
    })


@bp.api_route("/run/{test_id}/{run_id}/fetch_results", methods=READ_METHODS,
              name="api.testrun_api.fetch_results", dependencies=[api_login_required()])
def fetch_results(test_id: UUID, run_id: UUID) -> Response:
    tables = ResultsService().get_run_results(test_id=test_id, run_id=run_id)
    return ArgusJSONResponse({
        "status": "ok",
        "tables": tables
    })


@bp.api_route("/run/{run_type}/{run_id}", methods=READ_METHODS,
              name="api.testrun_api.get_testrun", dependencies=[api_login_required()])
def get_testrun(run_type: str, run_id: UUID) -> Response:
    service = TestRunService()
    test_run = service.get_run_response(run_type=run_type, run_id=run_id)
    return ArgusJSONResponse({
        "status": "ok",
        "response": test_run
    })


@bp.post("/test/{test_id}/run/{run_id}/status/set", name="api.testrun_api.set_testrun_status",
         dependencies=[api_login_required()])
def set_testrun_status(test_id: UUID, run_id: UUID, payload: dict = Body(...)) -> Response:
    new_status = payload.get("status")
    if not new_status:
        raise Exception("Status not specified in the request")
    service = TestRunService()
    result = service.change_run_status(
        test_id=test_id,
        run_id=run_id,
        new_status=TestStatus(new_status)
    )

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/tests/{plugin_name}/{run_id}/log/{log_name}/download", methods=READ_METHODS,
              name="api.testrun_api.download_log", dependencies=[api_login_required()])
def download_log(plugin_name: str, run_id: UUID, log_name: str) -> Response:
    service = TestRunService()
    result = service.get_log(
        plugin_name=plugin_name,
        run_id=run_id,
        log_name=log_name,
    )

    return redirect(result, code=302)


@bp.api_route("/tests/{plugin_name}/{run_id}/screenshot/{image_name}", methods=READ_METHODS,
              name="api.testrun_api.proxy_screenshot", dependencies=[api_login_required()])
def proxy_screenshot(plugin_name: str, run_id: UUID, image_name: str) -> Response:
    service = TestRunService()
    result = service.proxy_stored_s3_image(
        plugin_name=plugin_name,
        run_id=run_id,
        image_name=image_name,
    )

    return redirect(result, code=302)


@bp.post("/test/{test_id}/run/{run_id}/investigation_status/set",
         name="api.testrun_api.set_testrun_investigation_status",
         dependencies=[api_login_required()])
def set_testrun_investigation_status(test_id: UUID, run_id: UUID, payload: dict = Body(...)) -> Response:
    new_status = payload.get("investigation_status")
    if not new_status:
        raise Exception("Status not specified in the request")
    service = TestRunService()
    result = service.change_run_investigation_status(
        test_id=test_id,
        run_id=run_id,
        new_status=TestInvestigationStatus(new_status),
    )

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/test/{test_id}/run/{run_id}/assignee/set", name="api.testrun_api.set_testrun_assignee",
         dependencies=[api_login_required()])
def set_testrun_assignee(test_id: UUID, run_id: UUID, payload: dict = Body(...)) -> Response:
    assignee = payload.get("assignee")
    if not assignee:
        raise Exception("Assignee not specified in the request")
    service = TestRunService()
    result = service.change_run_assignee(
        test_id=test_id,
        run_id=run_id,
        new_assignee=UUID(assignee) if assignee != TestRunService.ASSIGNEE_PLACEHOLDER else None,
    )

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/test/{test_id}/run/{run_id}/issues/submit", name="api.testrun_api.issues_submit",
         dependencies=[api_login_required()])
def issues_submit(test_id: UUID, run_id: UUID, payload: dict = Body(...)) -> Response:
    service = IssueService()
    submit_result = service.submit(
        issue_url=payload["issue_url"],
        test_id=test_id,
        run_id=run_id
    )

    return ArgusJSONResponse({
        "status": "ok",
        "response": submit_result
    })


@bp.post("/test/{test_id}/run/{run_id}/issues/event/{event_id}/submit",
         name="api.testrun_api.issues_submit_for_event", dependencies=[api_login_required()])
def issues_submit_for_event(test_id: UUID, run_id: UUID, event_id: UUID, payload: dict = Body(...)) -> Response:
    service = IssueService()
    submit_result = service.submit_for_sct_event(
        issue_url=payload["issue_url"],
        test_id=test_id,
        event_id=event_id,
        run_id=run_id
    )

    return ArgusJSONResponse({
        "status": "ok",
        "response": submit_result
    })


@bp.api_route("/issues/get", methods=READ_METHODS, name="api.testrun_api.issues_get",
              dependencies=[api_login_required()])
def issues_get(
    filterKey: str = Query(""),
    id: str = Query(""),
    aggregateByIssue: int | None = Query(None),
    productVersion: str | None = Query(None),
    includeNoVersion: int = Query(0),
) -> Response:
    if not filterKey:
        raise Exception("Filter key not provided in the request")
    if not id:
        raise Exception("Id wasn't provided in the request")

    service = IssueService()
    issues = service.get(
        filter_key=filterKey,
        filter_id=UUID(id),
        aggregate_by_issue=bool(aggregateByIssue) if aggregateByIssue is not None else False,
        product_version=productVersion or None,
        include_no_version=bool(includeNoVersion),
    )

    return ArgusJSONResponse({
        "status": "ok",
        "response": issues
    })


@bp.post("/issues/delete", name="api.testrun_api.issues_delete",
         dependencies=[api_login_required()])
def issues_delete(payload: dict = Body(...)) -> Response:
    service = IssueService()
    result = service.delete(issue_id=payload["issue_id"], run_id=payload["run_id"])

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/comment/{comment_id}/get", methods=READ_METHODS,
              name="api.testrun_api.get_single_comment", dependencies=[api_login_required()])
def get_single_comment(comment_id: UUID) -> Response:
    service = TestRunService()
    comment = service.get_run_comment(
        comment_id=comment_id
    )

    return ArgusJSONResponse({
        "status": "ok",
        "response": comment
    })


@bp.post("/test/{test_id}/run/{run_id}/comments/submit",
         name="api.testrun_api.submit_testrun_comment", dependencies=[api_login_required()])
def submit_testrun_comment(test_id: UUID, run_id: UUID, payload: dict = Body(...)) -> Response:
    service = TestRunService()
    result = service.post_run_comment(
        test_id=test_id,
        run_id=run_id,
        message=payload["message"],
        reactions=payload["reactions"],
        mentions=payload["mentions"],
    )

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/test/{test_id}/run/{run_id}/comment/{comment_id}/update",
         name="api.testrun_api.test_run_update_comment", dependencies=[api_login_required()])
def test_run_update_comment(test_id: UUID, run_id: UUID, comment_id: UUID, payload: dict = Body(...)) -> Response:
    service = TestRunService()
    result = service.update_run_comment(
        test_id=test_id,
        run_id=run_id,
        comment_id=comment_id,
        message=payload["message"],
        reactions=payload["reactions"],
        mentions=payload["mentions"],
    )

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/test/{test_id}/run/{run_id}/comment/{comment_id}/delete",
         name="api.testrun_api.test_run_delete_comment", dependencies=[api_login_required()])
def test_run_delete_comment(test_id: UUID, run_id: UUID, comment_id: UUID) -> Response:
    service = TestRunService()
    result = service.delete_run_comment(
        test_id=test_id,
        run_id=run_id,
        comment_id=comment_id,
    )

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/terminate_stuck_runs", name="api.testrun_api.sct_terminate_stuck_runs",
         dependencies=[api_login_required()])
def sct_terminate_stuck_runs() -> Response:
    result = TestRunService().terminate_stuck_runs()
    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "total": result
        }
    })


@bp.post("/ignore_jobs", name="api.testrun_api.ignore_jobs", dependencies=[api_login_required()])
def ignore_jobs(payload: dict = Body(...)) -> Response:
    service = TestRunService()

    result = service.ignore_jobs(test_id=UUID(payload["testId"]), reason=payload["reason"])

    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "affectedJobs": result
        }
    })


@bp.post("/get_runs_by_test_id_run_id", name="api.testrun_api.get_runs_by_test_id_run_id",
         dependencies=[api_login_required()])
def get_runs_by_test_id_run_id(payload: list = Body(...)) -> Response:
    service = TestRunService()

    result = service.resolve_run_build_id_and_number_multiple(payload)

    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "runs": result
        }
    })


@bp.post("/jenkins/params", name="api.testrun_api.get_jenkins_job_params",
         dependencies=[api_login_required()])
def get_jenkins_job_params(payload: dict = Body(...)) -> Response:
    service = JenkinsService()

    result = service.retrieve_job_parameters(
        build_id=payload["buildId"],
        build_number=payload["buildNumber"],
        from_defaults=payload.get("fromDefaults", False),
    )

    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "parameters": result
        }
    })


@bp.post("/jenkins/build", name="api.testrun_api.build_jenkins_job",
         dependencies=[api_login_required()])
def build_jenkins_job(payload: dict = Body(...)) -> Response:
    service = JenkinsService()

    # scylla-cluster-tests jobs require exactly one Scylla version source to be
    # set, otherwise the build fails to start. Validate before triggering so the
    # caller (CLI/UI/API) gets a clear error instead of a broken run. Skipped
    # when the test/plugin can't be resolved (e.g. a brand-new job).
    try:
        test = ArgusTest.get(build_system_id=payload["buildId"])
    except DocumentNotFound:
        test = None
    if test and test.plugin_name == "scylla-cluster-tests":
        JenkinsService.validate_sct_version_source(payload["parameters"])

    result = service.build_job(build_id=payload["buildId"], params=payload["parameters"])

    response = {
        "queueItem": result
    }
    # The CLI opts in via includeBuildNumber to receive the guessed next build
    # number, so it can print a stable Argus run link without waiting for the
    # build to leave the queue. Omitted (not fatal) when it can't be resolved.
    if payload.get("includeBuildNumber"):
        next_build_number = service.next_build_number(build_id=payload["buildId"])
        if next_build_number > 0:
            response["nextBuildNumber"] = next_build_number

    return ArgusJSONResponse({
        "status": "ok",
        "response": response
    })


@bp.api_route("/jenkins/queue_info", methods=READ_METHODS,
              name="api.testrun_api.get_queue_info", dependencies=[api_login_required()])
def get_queue_info(queueItem: str = Query("")) -> Response:
    if not queueItem:
        raise Exception("No queueItem provided")
    service = JenkinsService()
    result = service.get_queue_info(int(queueItem))

    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "queueItem": result
        }
    })


@bp.api_route("/jenkins/clone/targets", methods=READ_METHODS,
              name="api.testrun_api.get_clone_targets", dependencies=[api_login_required()])
def get_clone_targets(testId: str = Query("")) -> Response:
    if not testId:
        raise Exception("No testId provided")
    service = JenkinsService()
    result = service.get_releases_for_clone(testId)

    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "targets": result
        }
    })


@bp.api_route("/jenkins/clone/groups", methods=READ_METHODS,
              name="api.testrun_api.get_groups_for_target", dependencies=[api_login_required()])
def get_groups_for_target(targetId: str = Query("")) -> Response:
    if not targetId:
        raise Exception("No targetId provided")
    service = JenkinsService()
    result = service.get_groups_for_release(targetId)

    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "groups": result
        }
    })


@bp.post("/jenkins/clone/create", name="api.testrun_api.clone_jenkins_job",
         dependencies=[api_login_required()])
def clone_jenkins_job(payload: dict = Body(...)) -> Response:
    service = JenkinsService()

    result = service.clone_job(
        current_test_id=payload["currentTestId"],
        new_name=payload["newName"],
        target=payload["target"],
        group=payload["group"],
        advanced_settings=payload["advancedSettings"],
    )

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/jenkins/clone/build", name="api.testrun_api.clone_build_jenkins_job",
         dependencies=[api_login_required()])
def clone_build_jenkins_job(payload: dict = Body(...)) -> Response:
    service = JenkinsService()

    result = service.clone_build_job(build_id=payload["buildId"], params=payload["parameters"])

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/jenkins/clone/settings", methods=READ_METHODS,
              name="api.testrun_api.get_clone_job_advanced_settings",
              dependencies=[api_login_required()])
def get_clone_job_advanced_settings(buildId: str = Query("")) -> Response:
    if not buildId:
        raise Exception("No testId provided")
    service = JenkinsService()
    result = service.get_advanced_settings(buildId)

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/jenkins/clone/settings/change", name="api.testrun_api.set_job_settings",
         dependencies=[api_login_required()])
def set_job_settings(payload: dict = Body(...)) -> Response:
    service = JenkinsService()
    test = ArgusTest.get(build_system_id=payload["buildId"])
    result = service.adjust_job_settings(build_id=test.build_system_id,
                                         plugin_name=test.plugin_name, settings=payload["settings"])

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.post("/jenkins/clone/settings/validate", name="api.testrun_api.clone_validate_new_settings",
         dependencies=[api_login_required()])
def clone_validate_new_settings(payload: dict = Body(...)) -> Response:
    service = JenkinsService()

    result = service.verify_job_settings(
        build_id=payload["buildId"], new_settings=payload["newSettings"])

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/pytest/{test_name}/results", methods=READ_METHODS,
              name="api.testrun_api.get_pytest_test_results", dependencies=[api_login_required()])
def get_pytest_test_results(
    test_name: str,
    before: str | None = Query(None),
    after: str | None = Query(None),
) -> Response:
    result = TestRunService().get_pytest_test_results(
        test_name=test_name, before=before, after=after)

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/pytest/{test_name}/stats/{field_name}/{aggr_function}", methods=READ_METHODS,
              name="api.testrun_api.get_pytest_test_field_stats",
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


@bp.api_route("/testrun/{filename:path}", methods=READ_METHODS, name="api.testrun_api.static",
              include_in_schema=False)
def static(filename: str) -> Response:
    # The blueprint this router replaces declared a static folder it never
    # shipped, so this path has only ever answered "not found" -- kept because
    # clients still ask for it.
    raise NotFound()
