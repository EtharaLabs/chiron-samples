import logging
from datetime import datetime, timezone
from uuid import UUID

import requests
from fastapi import APIRouter, Body, Query, Request
from starlette.responses import Response

from argus.backend.context import get_current_user
from argus.backend.controller.notification_api import bp as notifications_bp
from argus.backend.controller.client_api import bp as client_bp
from argus.backend.controller.testrun_api import bp as testrun_bp
from argus.backend.controller.team import bp as team_bp
from argus.backend.controller.view_api import bp as view_bp
from argus.backend.controller.planner_api import bp as planner_bp
from argus.backend.error_handlers import APIException
from argus.backend.metrics_labels import remote_addr
from argus.backend.models.web import ArgusRelease, ArgusGroup, ArgusTest
from argus.backend.responses import HTML_MEDIA_TYPE, redirect
from argus.backend.routing import READ_METHODS, attach
from argus.backend.service.argus_service import ArgusService, ScheduleUpdateRequest
from argus.backend.service.results_service import ResultsService
from argus.backend.service.stats import ReleaseStatsCollector
from argus.backend.service.testrun import TestRunService
from argus.backend.service.user import UserService, api_login_required
from argus.backend.urls import url_for
from argus.backend.util.config import Config
from argus.backend.util.encoders import ArgusJSONResponse

bp = APIRouter(prefix="/api/v1")
LOGGER = logging.getLogger(__name__)


@bp.api_route("/version", methods=READ_METHODS, name="api.app_version")
def app_version() -> Response:
    service = ArgusService()
    argus_version = service.get_version()
    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "commit_id": argus_version
        }
    })


@bp.api_route("/test/{build_id:path}/{build_number:int}", methods=READ_METHODS,
              name="api.get_run_by_build", dependencies=[api_login_required()])
def get_run_by_build(request: Request, build_id: str, build_number: int) -> Response:
    # JSON sibling of main.get_run_by_build: resolve a run from its
    # build_system_id + Jenkins build number and return its id and Argus URL.
    run = TestRunService().get_run_by_build_number(build_id, build_number)
    if not run:
        raise Exception(f"Run not found for {build_id} #{build_number}")
    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "run_id": str(run.id),
            "plugin_name": run._plugin_name,
            "url": url_for(request, "main.get_run_by_plugin", plugin_name=run._plugin_name, run_id=run.id, _external=True),
        }
    })


@bp.api_route("/releases", methods=READ_METHODS, name="api.releases",
              dependencies=[api_login_required()])
def releases(all: str = Query("")) -> Response:
    service = ArgusService()
    force_all = all
    all_releases = service.get_releases()
    return ArgusJSONResponse({
        "status": "ok",
        "response": [d.model_dump() for d in all_releases if d.enabled or force_all]
    })


@bp.api_route("/release/activity", methods=READ_METHODS, name="api.release_activity",
              dependencies=[api_login_required()])
def release_activity(releaseName: str = Query("")) -> Response:
    release_name = releaseName
    if not release_name:
        raise Exception("Release name not specified in the request")
    service = ArgusService()
    activity_data = service.fetch_release_activity(release_name)

    return ArgusJSONResponse({
        "status": "ok",
        "response": activity_data
    })


@bp.api_route("/release/planner/data", methods=READ_METHODS, name="api.release_planner_data",
              dependencies=[api_login_required()])
def release_planner_data(releaseId: str = Query("")) -> Response:
    release_id = releaseId
    if not release_id:
        raise Exception("Release Id not specified")
    service = ArgusService()
    planner_data = service.get_planner_data(release_id)
    return ArgusJSONResponse({
        "status": "ok",
        "response": planner_data
    })


@bp.api_route("/release/{release_id}/versions", methods=READ_METHODS, name="api.release_versions",
              dependencies=[api_login_required()])
def release_versions(release_id: UUID) -> Response:
    service = ArgusService()
    distinct_versions = service.get_distinct_release_versions(release_id=release_id)

    return ArgusJSONResponse({
        "status": "ok",
        "response": distinct_versions
    })


@bp.api_route("/release/{release_id}/pytest/results", methods=READ_METHODS,
              name="api.release_pytest_results", dependencies=[api_login_required()])
def release_pytest_results(release_id: UUID) -> Response:
    service = TestRunService()
    res = service.get_pytest_release_results(release_id=release_id)

    return ArgusJSONResponse({
        "status": "ok",
        "response": res
    })


@bp.api_route("/release/{release_id}/images", methods=READ_METHODS, name="api.release_images",
              dependencies=[api_login_required()])
def release_images(release_id: UUID) -> Response:
    service = ArgusService()
    distinct_images = service.get_distinct_release_images(release_id=release_id)

    return ArgusJSONResponse({
        "status": "ok",
        "response": distinct_images
    })


@bp.api_route("/release/planner/comment/get/test", methods=READ_METHODS,
              name="api.get_planner_comment_by_test")
def get_planner_comment_by_test(id: str = Query("")) -> Response:
    test_id = id
    if not test_id:
        raise Exception("TestId was not specified")
    service = ArgusService()
    planner_comments_by_test = service.get_planner_comment_by_test(UUID(test_id))

    return ArgusJSONResponse({
        "status": "ok",
        "response": planner_comments_by_test
    })


@bp.post("/release/schedules/comment/update", name="api.release_schedules_comment_update",
         dependencies=[api_login_required()])
def release_schedules_comment_update(payload: dict = Body(...)) -> Response:
    service = ArgusService()
    comment_update_result = service.update_schedule_comment(payload)

    return ArgusJSONResponse({
        "status": "ok",
        "response": comment_update_result
    })


@bp.api_route("/release/schedules", methods=READ_METHODS, name="api.release_schedules",
              dependencies=[api_login_required()])
def release_schedules(releaseId: str = Query("")) -> Response:
    release = releaseId
    if not release:
        raise Exception("No releaseId provided")
    service = ArgusService()
    release_schedules_data = service.get_schedules_for_release(release)

    return ArgusJSONResponse({
        "status": "ok",
        "response": release_schedules_data
    })


@bp.post("/release/schedules/assignee/update", name="api.release_schedules_assignee_update",
         dependencies=[api_login_required()])
def release_schedules_assignee_update(payload: dict = Body(...)) -> Response:
    service = ArgusService()
    assignee_update_status = service.update_schedule_assignees(payload)

    return ArgusJSONResponse({
        "status": "ok",
        "response": assignee_update_status
    })


@bp.api_route("/release/assignees/groups", methods=READ_METHODS, name="api.group_assignees",
              dependencies=[api_login_required()])
def group_assignees(
    releaseId: str = Query(""),
    version: str | None = Query(None),
    planId: str | None = Query(None),
) -> Response:
    if not releaseId:
        raise Exception("Missing releaseId")
    service = ArgusService()
    group_assignees_list = service.get_groups_assignees(releaseId, version, planId)

    return ArgusJSONResponse({
        "status": "ok",
        "response": group_assignees_list
    })


@bp.api_route("/release/assignees/tests", methods=READ_METHODS, name="api.tests_assignees",
              dependencies=[api_login_required()])
def tests_assignees(
    groupId: str = Query(""),
    version: str | None = Query(None),
    planId: str | None = Query(None),
) -> Response:
    if not groupId:
        raise Exception("Missing groupId")
    service = ArgusService()
    tests_assignees_list = service.get_tests_assignees(groupId, version, planId)

    return ArgusJSONResponse({
        "status": "ok",
        "response": tests_assignees_list
    })


@bp.post("/release/schedules/submit", name="api.release_schedules_submit",
         dependencies=[api_login_required()])
def release_schedules_submit(payload: dict = Body(...)) -> Response:
    service = ArgusService()
    schedule_submit_result = service.submit_new_schedule(
        release=payload["releaseId"],
        start_time=payload["start"],
        end_time=payload["end"],
        tests=payload["tests"],
        groups=payload["groups"],
        assignees=payload["assignees"],
        tag=payload["tag"],
        comments=payload.get("comments"),
        group_ids=payload.get("groupIds"),
    )

    return ArgusJSONResponse({
        "status": "ok",
        "response": schedule_submit_result
    })


@bp.post("/release/schedules/delete", name="api.release_schedules_delete",
         dependencies=[api_login_required()])
def release_schedules_delete(payload: dict = Body(...)) -> Response:
    service = ArgusService()
    schedule_delete_result = service.delete_schedule(payload)

    return ArgusJSONResponse({
        "status": "ok",
        "response": schedule_delete_result
    })


@bp.post("/release/schedules/update", name="api.release_schedule_update",
         dependencies=[api_login_required()])
def release_schedule_update(payload: dict = Body(...)) -> Response:
    req = ScheduleUpdateRequest(**payload)
    service = ArgusService()
    update_result = service.update_schedule(
        release_id=req.release_id,
        schedule_id=req.schedule_id,
        old_tests=req.old_tests,
        new_tests=req.new_tests,
        comments=req.comments,
        assignee=req.assignee
    )

    return ArgusJSONResponse({
        "status": "ok",
        "response": update_result
    })


@bp.api_route("/groups", methods=READ_METHODS, name="api.argus_groups",
              dependencies=[api_login_required()])
def argus_groups(releaseId: str = Query(""), all: str = Query("")) -> Response:
    if not releaseId:
        raise Exception("No releaseId provided")

    force_all = all
    service = ArgusService()
    groups = service.get_groups(UUID(releaseId))
    result_groups = [group.model_dump() for group in groups if group.enabled or force_all]

    return ArgusJSONResponse({
        "status": "ok",
        "response": result_groups
    })


@bp.api_route("/tests", methods=READ_METHODS, name="api.argus_tests",
              dependencies=[api_login_required()])
def argus_tests(groupId: str = Query(""), all: str = Query("")) -> Response:
    if not groupId:
        raise Exception("No groupId provided")
    force_all = all
    service = ArgusService()
    tests = service.get_tests(group_id=UUID(groupId))
    result_tests = [t.model_dump() for t in tests if t.enabled or force_all]

    return ArgusJSONResponse({
        "status": "ok",
        "response": result_tests
    })


@bp.api_route("/release/{release_id}/details", methods=READ_METHODS, name="api.get_release_details",
              dependencies=[api_login_required()])
def get_release_details(release_id: UUID) -> Response:
    release = ArgusRelease.get(id=release_id)
    return ArgusJSONResponse({
        "status": "ok",
        "response": release,
    })


@bp.api_route("/group/{group_id}/details", methods=READ_METHODS, name="api.get_group_details",
              dependencies=[api_login_required()])
def get_group_details(group_id: UUID) -> Response:
    group = ArgusGroup.get(id=group_id)
    return ArgusJSONResponse({
        "status": "ok",
        "response": group,
    })


@bp.api_route("/test/{test_id}/details", methods=READ_METHODS, name="api.get_test_details",
              dependencies=[api_login_required()])
def get_test_details(test_id: UUID) -> Response:
    test = ArgusTest.get(id=test_id)
    return ArgusJSONResponse({
        "status": "ok",
        "response": test
    })


@bp.post("/test/{test_id}/set_plugin", name="api.set_test_plugin",
         dependencies=[api_login_required()])
def set_test_plugin(test_id: UUID, payload: dict = Body(...)) -> Response:
    test: ArgusTest = ArgusTest.get(id=test_id)
    test.plugin_name = payload["plugin_name"]
    test.save()

    return ArgusJSONResponse({
        "status": "ok",
        "response": test
    })


@bp.api_route("/test-info", methods=READ_METHODS, name="api.test_info",
              dependencies=[api_login_required()])
def test_info(testId: str = Query("")) -> Response:
    if not testId:
        raise Exception("No testId provided")
    service = ArgusService()
    info = service.get_test_info(test_id=UUID(testId))

    return ArgusJSONResponse({
        "status": "ok",
        "response": info
    })


@bp.api_route("/test-results", methods=READ_METHODS, name="api.test_results",
              dependencies=[api_login_required()])
def test_results(
    request: Request,
    testId: str = Query(""),
    startDate: str | None = Query(None),
    endDate: str | None = Query(None),
    table_names: list[str] = Query(default=[], alias="tableNames[]"),
) -> Response:
    if not testId:
        raise Exception("No testId provided")

    start_date = datetime.fromisoformat(startDate).astimezone(timezone.utc) if startDate else None
    end_date = datetime.fromisoformat(endDate).astimezone(timezone.utc) if endDate else None

    service = ResultsService()
    if request.method == "HEAD":
        exists = service.is_results_exist(test_id=UUID(testId))
        return Response(status_code=200 if exists else 404, media_type=HTML_MEDIA_TYPE)

    graphs, ticks, releases_filters = service.get_test_graphs(test_id=UUID(
        testId), start_date=start_date, end_date=end_date, table_names=table_names)
    graph_views = service.get_argus_graph_views(test_id=UUID(testId))

    return ArgusJSONResponse({
        "status": "ok",
        "response": {"graphs": graphs, "ticks": ticks, "releases_filters": releases_filters, "graph_views": graph_views}
    })


@bp.post("/create-graph-view", name="api.create_graph_view", dependencies=[api_login_required()])
def create_graph_view(payload: dict = Body(...)) -> Response:
    service = ResultsService()
    graph_view = service.create_argus_graph_view(
        test_id=UUID(payload["testId"]), name=payload["name"], description=payload["description"])
    return ArgusJSONResponse({
        "status": "ok",
        "response": graph_view
    })


@bp.post("/update-graph-view", name="api.update_graph_view", dependencies=[api_login_required()])
def update_graph_view(payload: dict = Body(...)) -> Response:
    service = ResultsService()
    graph_view = service.update_argus_graph_view(
        test_id=UUID(payload["testId"]), view_id=UUID(payload["id"]), name=payload["name"],
        description=payload["description"], graphs=payload["graphs"])
    return ArgusJSONResponse({
        "status": "ok",
        "response": graph_view
    })


# TODO: remove
@bp.api_route("/test_run/comment/get", methods=READ_METHODS, name="api.get_test_run_comment",
              dependencies=[api_login_required()])
def get_test_run_comment(commentId: str = Query("")) -> Response:
    if not commentId:
        raise Exception("commentId wasn't specified in the request")
    service = ArgusService()
    comment = service.get_comment(comment_id=UUID(commentId))
    return ArgusJSONResponse({
        "status": "ok",
        "response": comment if comment else False
    })


@bp.api_route("/users", methods=READ_METHODS, name="api.user_info",
              dependencies=[api_login_required()])
def user_info() -> Response:
    result = UserService().get_users()

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/release/stats/v2", methods=READ_METHODS, name="api.release_stats_v2",
              dependencies=[api_login_required()])
def release_stats_v2(
    release: str | None = Query(None),
    limited: int = Query(...),
    productVersion: str | None = Query(None),
    imageId: str | None = Query(None),
    includeNoVersion: int = Query(1),
    force: int = Query(...),
) -> Response:
    stats = ReleaseStatsCollector(
        release_name=release, release_version=productVersion).collect(
            limited=bool(limited),
            force=bool(force),
            include_no_version=bool(includeNoVersion),
            image_id=imageId
    )

    return ArgusJSONResponse({
        "status": "ok",
        "response": stats
    })


@bp.api_route("/test_runs/poll", methods=READ_METHODS, name="api.test_runs_poll",
              dependencies=[api_login_required()])
def test_runs_poll() -> Response:
    raise APIException("This endpoint has been removed")


@bp.api_route("/test_run/poll", methods=READ_METHODS, name="api.test_run_poll_single",
              dependencies=[api_login_required()])
def test_run_poll_single() -> Response:
    raise APIException("This endpoint has been removed")


@bp.post("/release/create", name="api.release_create", dependencies=[api_login_required()])
def release_create(payload: dict = Body(...)) -> Response:
    service = ArgusService()
    result = service.create_release(payload)

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/artifact/resolveSize", methods=READ_METHODS, name="api.resolve_artifact_size",
              dependencies=[api_login_required()])
def resolve_artifact_size(l: str = Query("")) -> Response:
    if not l:
        raise Exception("No link provided")

    length = TestRunService().resolve_artifact_size(l)

    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "artifactSize": length,
        }
    })


@bp.api_route("/s3/{bucket_name}/{bucket_path:path}", methods=READ_METHODS,
              name="api.s3_generic_proxy", dependencies=[api_login_required()])
def s3_generic_proxy(bucket_name: str, bucket_path: str) -> Response:
    service = TestRunService()
    result = service.proxy_s3_file(
        bucket_name=bucket_name,
        bucket_path=bucket_path
    )

    return redirect(result, code=302)


@bp.api_route("/user/token", methods=READ_METHODS, name="api.user_token",
              dependencies=[api_login_required()])
def user_token() -> Response:
    token = UserService().get_or_generate_token(user=get_current_user())

    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "token": token
        }
    })


@bp.api_route("/user/jobs", methods=READ_METHODS, name="api.user_jobs",
              dependencies=[api_login_required()])
def user_jobs() -> Response:
    service = ArgusService()
    result = list(service.get_jobs_for_user(user=get_current_user()))

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/user/planned_jobs", methods=READ_METHODS, name="api.user_planned_jobs",
              dependencies=[api_login_required()])
def user_planned_jobs() -> Response:
    service = ArgusService()
    result = list(service.get_planned_jobs_for_user(user=get_current_user()))

    return ArgusJSONResponse({
        "status": "ok",
        "response": result
    })


@bp.api_route("/zeus/{endpoint:path}", methods=["GET", "POST", "HEAD", "PUT", "DELETE"],
              name="api.zeus_proxy", dependencies=[api_login_required()])
async def zeus_proxy(request: Request, endpoint: str) -> Response:
    zeus_host = Config.get("ZEUS_HOST")
    zeus_schema = Config.get("ZEUS_SCHEMA", "http")
    zeus_token = Config.get("ZEUS_TOKEN")
    if not zeus_host:
        raise Exception("ZEUS_HOST is not configured, proxying is impossible.")
    if not zeus_token:
        raise Exception("Missing authorization token for Zeus [ZEUS_TOKEN]")

    query_str = request.url.query
    method = request.method.lower()
    headers = dict(request.headers)
    headers["X-Forwarded-For"] = remote_addr(request)
    headers["X-Argus-Proxy"] = "1"
    headers["Authorization"] = f"Bearer {zeus_token}"
    body = await request.body()

    zeus_schema = Config.get("ZEUS_SCHEMA")

    session = requests.Session()
    proxy_request = requests.Request(
        method=method, url=f"{zeus_schema}://{zeus_host}/{endpoint}?{query_str}", headers=headers, data=body)
    prepared = proxy_request.prepare()

    response = session.send(prepared)

    return Response(content=response.content, status_code=response.status_code,
                    headers=dict(response.headers))


attach(bp, notifications_bp)
attach(bp, client_bp)
attach(bp, testrun_bp)
attach(bp, team_bp)
attach(bp, view_bp)
attach(bp, planner_bp)
