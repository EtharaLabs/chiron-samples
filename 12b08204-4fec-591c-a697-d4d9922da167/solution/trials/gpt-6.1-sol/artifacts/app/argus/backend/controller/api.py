from pydantic import BaseModel, ConfigDict
from argus.backend.http import validate_json_content, validate_parameter
from fastapi import APIRouter, Request, Query, Body, Depends
from starlette.responses import Response
from argus.backend.util.config import Config
from argus.backend.http import url_for, redirect_response, require_login
import logging
import logging
from datetime import datetime, timezone
from uuid import UUID
import requests
from argus.backend.error_handlers import APIException, handle_api_exception
from argus.backend.controller.notification_api import bp as notifications_bp
from argus.backend.controller.client_api import bp as client_bp
from argus.backend.controller.testrun_api import bp as testrun_bp
from argus.backend.controller.team import bp as team_bp
from argus.backend.controller.view_api import bp as view_bp
from argus.backend.controller.planner_api import bp as planner_bp
from argus.backend.service.argus_service import ArgusService, ScheduleUpdateRequest
from argus.backend.service.results_service import ResultsService
from argus.backend.service.testrun import TestRunService
from argus.backend.service.user import UserService
from argus.backend.service.stats import ReleaseStatsCollector
from argus.backend.models.web import ArgusRelease, ArgusGroup, ArgusTest, User, UserOauthToken
from argus.backend.http import ArgusRoute
bp = APIRouter(route_class=ArgusRoute, prefix='/api/v1')
bp.include_router(notifications_bp)
bp.include_router(client_bp)
bp.include_router(testrun_bp)
bp.include_router(team_bp)
bp.include_router(view_bp)
bp.include_router(planner_bp)
LOGGER = logging.getLogger(__name__)

@bp.api_route('/version', methods=['GET', 'HEAD'], name='api.app_version', dependencies=[], response_model=None)
def app_version(request: Request):
    service = ArgusService()
    argus_version = service.get_version()
    return {'status': 'ok', 'response': {'commit_id': argus_version}}

@bp.api_route('/test/{build_id:path}/{build_number:int}', methods=['GET', 'HEAD'], name='api.get_run_by_build', dependencies=[Depends(require_login)], response_model=None)
def get_run_by_build(request: Request, build_id: str, build_number: int):
    run = TestRunService().get_run_by_build_number(build_id, build_number)
    if not run:
        raise Exception(f'Run not found for {build_id} #{build_number}')
    return {'status': 'ok', 'response': {'run_id': str(run.id), 'plugin_name': run._plugin_name, 'url': url_for(request, 'main.get_run_by_plugin', plugin_name=run._plugin_name, run_id=run.id, _external=True)}}

@bp.api_route('/releases', methods=['GET', 'HEAD'], name='api.releases', dependencies=[Depends(require_login)], response_model=None)
def releases(request: Request, *, query_all: str | int | bool | None=Query(False, alias='all')):
    service = ArgusService()
    force_all = query_all
    all_releases = service.get_releases()
    response = {'status': 'ok', 'response': [d.model_dump() for d in all_releases if d.enabled or force_all]}
    return response

@bp.api_route('/release/activity', methods=['GET', 'HEAD'], name='api.release_activity', dependencies=[Depends(require_login)], response_model=None)
def release_activity(request: Request, *, query_releaseName: str | None=Query(..., alias='releaseName')):
    release_name = query_releaseName
    if not release_name:
        raise Exception('Release name not specified in the request')
    service = ArgusService()
    activity_data = service.fetch_release_activity(release_name)
    return {'status': 'ok', 'response': activity_data}

@bp.api_route('/release/planner/data', methods=['GET', 'HEAD'], name='api.release_planner_data', dependencies=[Depends(require_login)], response_model=None)
def release_planner_data(request: Request, *, query_releaseId: str | None=Query(..., alias='releaseId')):
    release_id = query_releaseId
    if not release_id:
        raise Exception('Release Id not specified')
    service = ArgusService()
    planner_data = service.get_planner_data(release_id)
    return {'status': 'ok', 'response': planner_data}

@bp.api_route('/release/{release_id}/versions', methods=['GET', 'HEAD'], name='api.release_versions', dependencies=[Depends(require_login)], response_model=None)
def release_versions(request: Request, release_id: UUID):
    release_id = str(release_id) if release_id is not None else None
    validate_parameter(release_id, UUID, 'release_id')
    release_id = UUID(release_id)
    service = ArgusService()
    distinct_versions = service.get_distinct_release_versions(release_id=release_id)
    return {'status': 'ok', 'response': distinct_versions}

@bp.api_route('/release/{release_id}/pytest/results', methods=['GET', 'HEAD'], name='api.release_pytest_results', dependencies=[Depends(require_login)], response_model=None)
def release_pytest_results(request: Request, release_id: UUID):
    release_id = str(release_id) if release_id is not None else None
    validate_parameter(release_id, UUID, 'release_id')
    release_id = UUID(release_id)
    service = TestRunService()
    res = service.get_pytest_release_results(release_id=release_id)
    return {'status': 'ok', 'response': res}

@bp.api_route('/release/{release_id}/images', methods=['GET', 'HEAD'], name='api.release_images', dependencies=[Depends(require_login)], response_model=None)
def release_images(request: Request, release_id: UUID):
    release_id = str(release_id) if release_id is not None else None
    validate_parameter(release_id, UUID, 'release_id')
    release_id = UUID(release_id)
    service = ArgusService()
    distinct_images = service.get_distinct_release_images(release_id=release_id)
    return {'status': 'ok', 'response': distinct_images}

@bp.api_route('/release/planner/comment/get/test', methods=['GET', 'HEAD'], name='api.get_planner_comment_by_test', dependencies=[], response_model=None)
def get_planner_comment_by_test(request: Request, *, query_id: UUID | None=Query(..., alias='id')):
    query_id = str(query_id) if query_id is not None else None
    validate_parameter(query_id, UUID, 'query_id')
    test_id = query_id
    if not test_id:
        raise Exception('TestId was not specified')
    service = ArgusService()
    planner_comments_by_test = service.get_planner_comment_by_test(UUID(test_id))
    response = {'status': 'ok', 'response': planner_comments_by_test}
    return response

@bp.api_route('/release/schedules/comment/update', methods=['POST'], name='api.release_schedules_comment_update', dependencies=[Depends(require_login)], response_model=None)
def release_schedules_comment_update(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    if not ('application/json' in request.headers.get('content-type', '') or '+json' in request.headers.get('content-type', '')):
        raise Exception('Content-Type mismatch, expected application/json, got:', request.headers.get('content-type'))
    request_payload = body_data
    service = ArgusService()
    comment_update_result = service.update_schedule_comment(request_payload)
    return {'status': 'ok', 'response': comment_update_result}

@bp.api_route('/release/schedules', methods=['GET', 'HEAD'], name='api.release_schedules', dependencies=[Depends(require_login)], response_model=None)
def release_schedules(request: Request, *, query_releaseId: str | None=Query(..., alias='releaseId')):
    release = query_releaseId
    if not release:
        raise Exception('No releaseId provided')
    service = ArgusService()
    release_schedules_data = service.get_schedules_for_release(release)
    return {'status': 'ok', 'response': release_schedules_data}

@bp.api_route('/release/schedules/assignee/update', methods=['POST'], name='api.release_schedules_assignee_update', dependencies=[Depends(require_login)], response_model=None)
def release_schedules_assignee_update(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    if not ('application/json' in request.headers.get('content-type', '') or '+json' in request.headers.get('content-type', '')):
        raise Exception('Content-Type mismatch, expected application/json, got:', request.headers.get('content-type'))
    request_payload = body_data
    service = ArgusService()
    assignee_update_status = service.update_schedule_assignees(request_payload)
    return {'status': 'ok', 'response': assignee_update_status}

@bp.api_route('/release/assignees/groups', methods=['GET', 'HEAD'], name='api.group_assignees', dependencies=[Depends(require_login)], response_model=None)
def group_assignees(request: Request, *, query_releaseId: str | None=Query(..., alias='releaseId'), query_version: str | None=Query(None, alias='version'), query_planId: str | None=Query(None, alias='planId')):
    release_id = query_releaseId
    version = query_version
    plan_id = query_planId
    if not release_id:
        raise Exception('Missing releaseId')
    service = ArgusService()
    group_assignees_list = service.get_groups_assignees(release_id, version, plan_id)
    return {'status': 'ok', 'response': group_assignees_list}

@bp.api_route('/release/assignees/tests', methods=['GET', 'HEAD'], name='api.tests_assignees', dependencies=[Depends(require_login)], response_model=None)
def tests_assignees(request: Request, *, query_groupId: str | None=Query(..., alias='groupId'), query_version: str | None=Query(None, alias='version'), query_planId: str | None=Query(None, alias='planId')):
    group_id = query_groupId
    version = query_version
    plan_id = query_planId
    if not group_id:
        raise Exception('Missing groupId')
    service = ArgusService()
    tests_assignees_list = service.get_tests_assignees(group_id, version, plan_id)
    return {'status': 'ok', 'response': tests_assignees_list}

class ReleaseSchedulesSubmitBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    assignees: object
    end: object
    groups: object
    releaseId: object
    start: object
    tag: object
    tests: object

@bp.api_route('/release/schedules/submit', methods=['POST'], name='api.release_schedules_submit', dependencies=[Depends(require_login)], response_model=None)
def release_schedules_submit(request: Request, *, body_data: ReleaseSchedulesSubmitBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    if not ('application/json' in request.headers.get('content-type', '') or '+json' in request.headers.get('content-type', '')):
        raise Exception('Content-Type mismatch, expected application/json, got:', request.headers.get('content-type'))
    payload = body_data
    service = ArgusService()
    schedule_submit_result = service.submit_new_schedule(release=payload['releaseId'], start_time=payload['start'], end_time=payload['end'], tests=payload['tests'], groups=payload['groups'], assignees=payload['assignees'], tag=payload['tag'], comments=payload.get('comments'), group_ids=payload.get('groupIds'))
    return {'status': 'ok', 'response': schedule_submit_result}

@bp.api_route('/release/schedules/delete', methods=['POST'], name='api.release_schedules_delete', dependencies=[Depends(require_login)], response_model=None)
def release_schedules_delete(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    if not ('application/json' in request.headers.get('content-type', '') or '+json' in request.headers.get('content-type', '')):
        raise Exception('Content-Type mismatch, expected application/json, got:', request.headers.get('content-type'))
    request_payload = body_data
    service = ArgusService()
    schedule_delete_result = service.delete_schedule(request_payload)
    return {'status': 'ok', 'response': schedule_delete_result}

@bp.api_route('/release/schedules/update', methods=['POST'], name='api.release_schedule_update', dependencies=[Depends(require_login)], response_model=None)
def release_schedule_update(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = body_data
    req = ScheduleUpdateRequest(**payload)
    service = ArgusService()
    update_result = service.update_schedule(release_id=req.release_id, schedule_id=req.schedule_id, old_tests=req.old_tests, new_tests=req.new_tests, comments=req.comments, assignee=req.assignee)
    return {'status': 'ok', 'response': update_result}

@bp.api_route('/groups', methods=['GET', 'HEAD'], name='api.argus_groups', dependencies=[Depends(require_login)], response_model=None)
def argus_groups(request: Request, *, query_releaseId: UUID | None=Query(..., alias='releaseId'), query_all: str | int | bool | None=Query(False, alias='all')):
    query_releaseId = str(query_releaseId) if query_releaseId is not None else None
    validate_parameter(query_releaseId, UUID, 'query_releaseId')
    release_id = query_releaseId
    if not release_id:
        raise Exception('No releaseId provided')
    force_all = query_all
    service = ArgusService()
    groups = service.get_groups(UUID(release_id))
    result_groups = [g.model_dump() for g in groups if g.enabled or force_all]
    response = {'status': 'ok', 'response': result_groups}
    return response

@bp.api_route('/tests', methods=['GET', 'HEAD'], name='api.argus_tests', dependencies=[Depends(require_login)], response_model=None)
def argus_tests(request: Request, *, query_groupId: UUID | None=Query(..., alias='groupId'), query_all: str | int | bool | None=Query(False, alias='all')):
    query_groupId = str(query_groupId) if query_groupId is not None else None
    validate_parameter(query_groupId, UUID, 'query_groupId')
    group_id = query_groupId
    if not group_id:
        raise Exception('No groupId provided')
    force_all = query_all
    service = ArgusService()
    tests = service.get_tests(group_id=UUID(group_id))
    result_tests = [t.model_dump() for t in tests if t.enabled or force_all]
    response = {'status': 'ok', 'response': result_tests}
    return response

@bp.api_route('/release/{release_id}/details', methods=['GET', 'HEAD'], name='api.get_release_details', dependencies=[Depends(require_login)], response_model=None)
def get_release_details(request: Request, release_id: UUID):
    release_id = str(release_id) if release_id is not None else None
    validate_parameter(release_id, UUID, 'release_id')
    release = ArgusRelease.get(id=UUID(release_id))
    response = {'status': 'ok', 'response': release}
    return response

@bp.api_route('/group/{group_id}/details', methods=['GET', 'HEAD'], name='api.get_group_details', dependencies=[Depends(require_login)], response_model=None)
def get_group_details(request: Request, group_id: UUID):
    group_id = str(group_id) if group_id is not None else None
    validate_parameter(group_id, UUID, 'group_id')
    group = ArgusGroup.get(id=UUID(group_id))
    response = {'status': 'ok', 'response': group}
    return response

@bp.api_route('/test/{test_id}/details', methods=['GET', 'HEAD'], name='api.get_test_details', dependencies=[Depends(require_login)], response_model=None)
def get_test_details(request: Request, test_id: UUID):
    test_id = str(test_id) if test_id is not None else None
    validate_parameter(test_id, UUID, 'test_id')
    test = ArgusTest.get(id=UUID(test_id))
    response = {'status': 'ok', 'response': test}
    return response

class SetTestPluginBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    plugin_name: object

@bp.api_route('/test/{test_id}/set_plugin', methods=['POST'], name='api.set_test_plugin', dependencies=[Depends(require_login)], response_model=None)
def set_test_plugin(request: Request, test_id: UUID, *, body_data: SetTestPluginBody=Body(...)):
    body_data = body_data.model_dump()
    test_id = str(test_id) if test_id is not None else None
    validate_parameter(test_id, UUID, 'test_id')
    validate_json_content(request)
    payload = body_data
    current_user: User = request.state.user
    test: ArgusTest = ArgusTest.get(id=UUID(test_id))
    test.plugin_name = payload['plugin_name']
    test.save()
    return {'status': 'ok', 'response': test}

@bp.api_route('/test-info', methods=['GET', 'HEAD'], name='api.test_info', dependencies=[Depends(require_login)], response_model=None)
def test_info(request: Request, *, query_testId: UUID | None=Query(..., alias='testId')):
    query_testId = str(query_testId) if query_testId is not None else None
    validate_parameter(query_testId, UUID, 'query_testId')
    test_id = query_testId
    if not test_id:
        raise Exception('No testId provided')
    service = ArgusService()
    info = service.get_test_info(test_id=UUID(test_id))
    return {'status': 'ok', 'response': info}

@bp.api_route('/test-results', methods=['GET', 'HEAD'], name='api.test_results', dependencies=[Depends(require_login)], response_model=None)
def test_results(request: Request, *, query_testId: UUID | None=Query(..., alias='testId'), query_startDate: str | None=Query(None, alias='startDate'), query_endDate: str | None=Query(None, alias='endDate'), query_tableNames__: list[str]=Query([], alias='tableNames[]')):
    query_testId = str(query_testId) if query_testId is not None else None
    validate_parameter(query_testId, UUID, 'query_testId')
    validate_parameter(query_testId, UUID, 'query_testId')
    validate_parameter(query_testId, UUID, 'query_testId')
    test_id = query_testId
    start_date_str = query_startDate
    end_date_str = query_endDate
    table_names = query_tableNames__
    if not test_id:
        raise Exception('No testId provided')
    start_date = datetime.fromisoformat(start_date_str).astimezone(timezone.utc) if start_date_str else None
    end_date = datetime.fromisoformat(end_date_str).astimezone(timezone.utc) if end_date_str else None
    service = ResultsService()
    if request.method == 'HEAD':
        exists = service.is_results_exist(test_id=UUID(test_id))
        return Response(status_code=200 if exists else 404)
    graphs, ticks, releases_filters = service.get_test_graphs(test_id=UUID(test_id), start_date=start_date, end_date=end_date, table_names=table_names)
    graph_views = service.get_argus_graph_views(test_id=UUID(test_id))
    return {'status': 'ok', 'response': {'graphs': graphs, 'ticks': ticks, 'releases_filters': releases_filters, 'graph_views': graph_views}}

class CreateGraphViewBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    description: object
    name: object
    testId: object

@bp.api_route('/create-graph-view', methods=['POST'], name='api.create_graph_view', dependencies=[Depends(require_login)], response_model=None)
def create_graph_view(request: Request, *, body_data: CreateGraphViewBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    service = ResultsService()
    test_id = payload['testId']
    name = payload['name']
    description = payload['description']
    graph_view = service.create_argus_graph_view(test_id=UUID(test_id), name=name, description=description)
    return {'status': 'ok', 'response': graph_view}

class UpdateGraphViewBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    description: object
    graphs: object
    id: object
    name: object
    testId: object

@bp.api_route('/update-graph-view', methods=['POST'], name='api.update_graph_view', dependencies=[Depends(require_login)], response_model=None)
def update_graph_view(request: Request, *, body_data: UpdateGraphViewBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    service = ResultsService()
    test_id = payload['testId']
    id = payload['id']
    name = payload['name']
    description = payload['description']
    graphs = payload['graphs']
    graph_view = service.update_argus_graph_view(test_id=UUID(test_id), view_id=UUID(id), name=name, description=description, graphs=graphs)
    return {'status': 'ok', 'response': graph_view}

@bp.api_route('/test_run/comment/get', methods=['GET', 'HEAD'], name='api.get_test_run_comment', dependencies=[Depends(require_login)], response_model=None)
def get_test_run_comment(request: Request, *, query_commentId: UUID | None=Query(..., alias='commentId')):
    query_commentId = str(query_commentId) if query_commentId is not None else None
    validate_parameter(query_commentId, UUID, 'query_commentId')
    comment_id = query_commentId
    if not comment_id:
        raise Exception("commentId wasn't specified in the request")
    service = ArgusService()
    comment = service.get_comment(comment_id=UUID(comment_id))
    return {'status': 'ok', 'response': comment if comment else False}

@bp.api_route('/users', methods=['GET', 'HEAD'], name='api.user_info', dependencies=[Depends(require_login)], response_model=None)
def user_info(request: Request):
    result = UserService().get_users()
    return {'status': 'ok', 'response': result}

@bp.api_route('/release/stats/v2', methods=['GET', 'HEAD'], name='api.release_stats_v2', dependencies=[Depends(require_login)], response_model=None)
def release_stats_v2(request: Request, *, query_release: str | None=Query(None, alias='release'), query_limited: int | None=Query(None, alias='limited'), query_productVersion: str | None=Query(None, alias='productVersion'), query_imageId: str | None=Query(None, alias='imageId'), query_includeNoVersion: int | None=Query(True, alias='includeNoVersion'), query_force: int | None=Query(None, alias='force')):
    query_force = str(query_force) if query_force is not None else None
    query_includeNoVersion = str(query_includeNoVersion) if query_includeNoVersion is not None else None
    query_limited = str(query_limited) if query_limited is not None else None
    validate_parameter(query_limited, int, 'query_limited')
    validate_parameter(query_includeNoVersion, int, 'query_includeNoVersion')
    validate_parameter(query_force, int, 'query_force')
    request.scope['query_string'].decode(encoding='UTF-8')
    release = query_release
    limited = bool(int(query_limited))
    version = query_productVersion
    image_id = query_imageId
    include_no_version = bool(int(query_includeNoVersion))
    force = bool(int(query_force))
    stats = ReleaseStatsCollector(release_name=release, release_version=version).collect(limited=limited, force=force, include_no_version=include_no_version, image_id=image_id, request=request)
    res = {'status': 'ok', 'response': stats}
    return res

@bp.api_route('/test_runs/poll', methods=['GET', 'HEAD'], name='api.test_runs_poll', dependencies=[Depends(require_login)], response_model=None)
def test_runs_poll(request: Request):
    raise APIException('This endpoint has been removed')

@bp.api_route('/test_run/poll', methods=['GET', 'HEAD'], name='api.test_run_poll_single', dependencies=[Depends(require_login)], response_model=None)
def test_run_poll_single(request: Request):
    raise APIException('This endpoint has been removed')

@bp.api_route('/release/create', methods=['POST'], name='api.release_create', dependencies=[Depends(require_login)], response_model=None)
def release_create(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    if not ('application/json' in request.headers.get('content-type', '') or '+json' in request.headers.get('content-type', '')):
        raise Exception('Content-Type mismatch, expected application/json, got:', request.headers.get('content-type'))
    request_payload = body_data
    service = ArgusService()
    result = service.create_release(request_payload, request=request)
    return {'status': 'ok', 'response': result}

@bp.api_route('/artifact/resolveSize', methods=['GET', 'HEAD'], name='api.resolve_artifact_size', dependencies=[Depends(require_login)], response_model=None)
def resolve_artifact_size(request: Request, *, query_l: str | None=Query(..., alias='l')):
    link = query_l
    if not link:
        raise Exception('No link provided')
    length = TestRunService().resolve_artifact_size(link)
    return {'status': 'ok', 'response': {'artifactSize': length}}

@bp.api_route('/s3/{bucket_name}/{bucket_path:path}', methods=['GET', 'HEAD'], name='api.s3_generic_proxy', dependencies=[Depends(require_login)], response_model=None)
def s3_generic_proxy(request: Request, bucket_name: str, bucket_path: str):
    service = TestRunService()
    result = service.proxy_s3_file(bucket_name=bucket_name, bucket_path=bucket_path)
    return redirect_response(result, code=302)

@bp.api_route('/user/token', methods=['GET', 'HEAD'], name='api.user_token', dependencies=[Depends(require_login)], response_model=None)
def user_token(request: Request):
    token = UserService().get_or_generate_token(user=request.state.user)
    return {'status': 'ok', 'response': {'token': token}}

@bp.api_route('/user/jobs', methods=['GET', 'HEAD'], name='api.user_jobs', dependencies=[Depends(require_login)], response_model=None)
def user_jobs(request: Request):
    service = ArgusService()
    result = list(service.get_jobs_for_user(user=request.state.user))
    return {'status': 'ok', 'response': result}

@bp.api_route('/user/planned_jobs', methods=['GET', 'HEAD'], name='api.user_planned_jobs', dependencies=[Depends(require_login)], response_model=None)
def user_planned_jobs(request: Request):
    service = ArgusService()
    result = list(service.get_planned_jobs_for_user(user=request.state.user))
    return {'status': 'ok', 'response': result}

@bp.api_route('/zeus/{endpoint:path}', methods=['GET', 'POST', 'HEAD', 'PUT', 'DELETE'], name='api.zeus_proxy', dependencies=[Depends(require_login)], response_model=None)
def zeus_proxy(request: Request, endpoint: str):
    zeus_host = Config.load_yaml_config().get('ZEUS_HOST')
    zeus_schema = Config.load_yaml_config().get('ZEUS_SCHEMA', 'http')
    zeus_token = Config.load_yaml_config().get('ZEUS_TOKEN')
    if not zeus_host:
        raise Exception('ZEUS_HOST is not configured, proxying is impossible.')
    if not zeus_token:
        raise Exception('Missing authorization token for Zeus [ZEUS_TOKEN]')
    query_str = request.scope['query_string'].decode('utf-8')
    method = request.method.lower()
    headers = dict(request.headers)
    headers['X-Forwarded-For'] = request.client.host
    headers['X-Argus-Proxy'] = '1'
    headers['Authorization'] = f'Bearer {zeus_token}'
    body = request.state.body
    zeus_host = Config.load_yaml_config().get('ZEUS_HOST')
    zeus_schema = Config.load_yaml_config().get('ZEUS_SCHEMA')
    proxy_session = requests.Session()
    proxy_request = requests.Request(method=method, url=f'{zeus_schema}://{zeus_host}/{endpoint}?{query_str}', headers=headers, data=body)
    prepared = proxy_request.prepare()
    response = proxy_session.send(prepared)
    return Response(response.content, status_code=response.status_code, headers=dict(response.headers))
bp.routes.sort(key=lambda r: ('{path:path}' in getattr(r, 'path', ''), sum((1 for c in getattr(r, 'path', '') if c == '{')), -len(getattr(r, 'path', ''))))
