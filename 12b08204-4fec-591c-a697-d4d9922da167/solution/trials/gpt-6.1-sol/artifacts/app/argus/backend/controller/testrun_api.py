from pydantic import BaseModel, ConfigDict
from argus.backend.http import validate_json_content, validate_parameter
from fastapi import APIRouter, Request, Query, Body, Depends
from argus.backend.util.config import Config
from argus.backend.http import redirect_response, require_login
import logging
import logging
from uuid import UUID
import magic
from coodie.exceptions import DocumentNotFound
from argus.backend.error_handlers import handle_api_exception
from argus.backend.models.web import ArgusTest
from argus.backend.service.github_service import GithubService
from argus.backend.service.issue_service import IssueService
from argus.backend.service.jenkins_service import JenkinsService
from argus.backend.service.jira_service import JiraService
from argus.backend.service.results_service import ResultsService
from argus.backend.service.testrun import TestRunService
from argus.common.enums import TestInvestigationStatus, TestStatus
from argus.backend.http import ArgusRoute
bp = APIRouter(route_class=ArgusRoute, prefix='')
LOGGER = logging.getLogger(__name__)

@bp.api_route('/test/{test_id}/runs', methods=['GET', 'HEAD'], name='api.testrun_api.get_runs_for_test', dependencies=[Depends(require_login)], response_model=None)
def get_runs_for_test(request: Request, test_id: UUID, *, query_limit: int | None=Query(None, alias='limit'), query_before: str | None=Query(None, alias='before'), query_after: str | None=Query(None, alias='after'), query_full: str | None=Query(None, alias='full'), query_additionalRuns__: list[str]=Query([], alias='additionalRuns[]')):
    test_id = str(test_id) if test_id is not None else None
    query_limit = str(query_limit) if query_limit is not None else None
    validate_parameter(query_limit, int, 'query_limit')
    validate_parameter(test_id, UUID, 'test_id')
    "\n        Fetch test runs for a test using test id.\n        This endpoint accepts the following query parameters\n        limit (int) - How many runs from a partition to fetch\n        before (float) - Timestamp to filter for runs submitted before it\n        after (float) - Timestamp to filter for runs submitted after it\n        full (str) - Any value here (for API usage purposes, '1') returns\n                    the complete object instead of just meta fields\n    "
    limit = query_limit
    before = query_before
    after = query_after
    full = query_full
    if not limit:
        limit = 10
    else:
        limit = int(limit)
    additional_runs = [UUID(run) for run in query_additionalRuns__]
    service = TestRunService()
    runs = service.get_runs_by_test_id(test_id=UUID(test_id), additional_runs=additional_runs, limit=limit, full=bool(full), before=before, after=after, request=request)
    return {'status': 'ok', 'response': runs}

@bp.api_route('/run/{run_id}/type', methods=['GET', 'HEAD'], name='api.testrun_api.get_type_for_run', dependencies=[Depends(require_login)], response_model=None)
def get_type_for_run(request: Request, run_id: str):
    service = TestRunService()
    run_type = service.get_test_type_for_run(run_id)
    return {'status': 'ok', 'response': {'run_type': run_type}}

@bp.api_route('/run/{run_type}/{run_id}', methods=['GET', 'HEAD'], name='api.testrun_api.get_testrun', dependencies=[Depends(require_login)], response_model=None)
def get_testrun(request: Request, run_type: str, run_id: UUID):
    run_id = str(run_id) if run_id is not None else None
    validate_parameter(run_id, UUID, 'run_id')
    run_id = UUID(run_id)
    service = TestRunService()
    test_run = service.get_run_response(run_type=run_type, run_id=run_id)
    return {'status': 'ok', 'response': test_run}

@bp.api_route('/run/{run_id}/activity', methods=['GET', 'HEAD'], name='api.testrun_api.test_run_activity', dependencies=[Depends(require_login)], response_model=None)
def test_run_activity(request: Request, run_id: UUID):
    run_id = str(run_id) if run_id is not None else None
    validate_parameter(run_id, UUID, 'run_id')
    run_id = UUID(run_id)
    service = TestRunService()
    activity = service.get_run_events(run_id=run_id)
    return {'status': 'ok', 'response': activity}

@bp.api_route('/run/{test_id}/{run_id}/fetch_results', methods=['GET', 'HEAD'], name='api.testrun_api.fetch_results', dependencies=[Depends(require_login)], response_model=None)
def fetch_results(request: Request, test_id: UUID, run_id: UUID):
    run_id = str(run_id) if run_id is not None else None
    test_id = str(test_id) if test_id is not None else None
    validate_parameter(test_id, UUID, 'test_id')
    validate_parameter(run_id, UUID, 'run_id')
    tables = ResultsService().get_run_results(test_id=UUID(test_id), run_id=UUID(run_id))
    return {'status': 'ok', 'tables': tables}

@bp.api_route('/test/{test_id}/run/{run_id}/status/set', methods=['POST'], name='api.testrun_api.set_testrun_status', dependencies=[Depends(require_login)], response_model=None)
def set_testrun_status(request: Request, test_id: UUID, run_id: UUID, *, body_data: object=Body(...)):
    run_id = str(run_id) if run_id is not None else None
    test_id = str(test_id) if test_id is not None else None
    validate_parameter(test_id, UUID, 'test_id')
    validate_parameter(run_id, UUID, 'run_id')
    validate_json_content(request)
    payload = body_data
    new_status = payload.get('status')
    if not new_status:
        raise Exception('Status not specified in the request')
    service = TestRunService()
    result = service.change_run_status(test_id=UUID(test_id), run_id=UUID(run_id), new_status=TestStatus(new_status), request=request)
    return {'status': 'ok', 'response': result}

@bp.api_route('/tests/{plugin_name}/{run_id}/log/{log_name}/download', methods=['GET', 'HEAD'], name='api.testrun_api.download_log', dependencies=[Depends(require_login)], response_model=None)
def download_log(request: Request, plugin_name: str, run_id: UUID, log_name: str):
    run_id = str(run_id) if run_id is not None else None
    validate_parameter(run_id, UUID, 'run_id')
    service = TestRunService()
    result = service.get_log(plugin_name=plugin_name, run_id=UUID(run_id), log_name=log_name)
    return redirect_response(result, code=302)

@bp.api_route('/tests/{plugin_name}/{run_id}/screenshot/{image_name}', methods=['GET', 'HEAD'], name='api.testrun_api.proxy_screenshot', dependencies=[Depends(require_login)], response_model=None)
def proxy_screenshot(request: Request, plugin_name: str, run_id: UUID, image_name: str):
    run_id = str(run_id) if run_id is not None else None
    validate_parameter(run_id, UUID, 'run_id')
    service = TestRunService()
    result = service.proxy_stored_s3_image(plugin_name=plugin_name, run_id=UUID(run_id), image_name=image_name)
    return redirect_response(result, code=302)

@bp.api_route('/test/{test_id}/run/{run_id}/investigation_status/set', methods=['POST'], name='api.testrun_api.set_testrun_investigation_status', dependencies=[Depends(require_login)], response_model=None)
def set_testrun_investigation_status(request: Request, test_id: UUID, run_id: UUID, *, body_data: object=Body(...)):
    run_id = str(run_id) if run_id is not None else None
    test_id = str(test_id) if test_id is not None else None
    validate_parameter(test_id, UUID, 'test_id')
    validate_parameter(run_id, UUID, 'run_id')
    validate_json_content(request)
    payload = body_data
    new_status = payload.get('investigation_status')
    if not new_status:
        raise Exception('Status not specified in the request')
    service = TestRunService()
    result = service.change_run_investigation_status(test_id=UUID(test_id), run_id=UUID(run_id), new_status=TestInvestigationStatus(new_status), request=request)
    return {'status': 'ok', 'response': result}

@bp.api_route('/test/{test_id}/run/{run_id}/assignee/set', methods=['POST'], name='api.testrun_api.set_testrun_assignee', dependencies=[Depends(require_login)], response_model=None)
def set_testrun_assignee(request: Request, test_id: UUID, run_id: UUID, *, body_data: object=Body(...)):
    run_id = str(run_id) if run_id is not None else None
    test_id = str(test_id) if test_id is not None else None
    validate_parameter(test_id, UUID, 'test_id')
    validate_parameter(run_id, UUID, 'run_id')
    validate_json_content(request)
    payload = body_data
    assignee = payload.get('assignee')
    if not assignee:
        raise Exception('Assignee not specified in the request')
    service = TestRunService()
    result = service.change_run_assignee(test_id=UUID(test_id), run_id=UUID(run_id), new_assignee=UUID(assignee) if assignee != TestRunService.ASSIGNEE_PLACEHOLDER else None, request=request)
    return {'status': 'ok', 'response': result}

class IssuesSubmitBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    issue_url: object

@bp.api_route('/test/{test_id}/run/{run_id}/issues/submit', methods=['POST'], name='api.testrun_api.issues_submit', dependencies=[Depends(require_login)], response_model=None)
def issues_submit(request: Request, test_id: UUID, run_id: UUID, *, body_data: IssuesSubmitBody=Body(...)):
    body_data = body_data.model_dump()
    run_id = str(run_id) if run_id is not None else None
    test_id = str(test_id) if test_id is not None else None
    validate_parameter(test_id, UUID, 'test_id')
    validate_parameter(run_id, UUID, 'run_id')
    validate_json_content(request)
    payload = body_data
    service = IssueService()
    submit_result = service.submit(issue_url=payload['issue_url'], test_id=UUID(test_id), run_id=UUID(run_id), request=request)
    return {'status': 'ok', 'response': submit_result}

class IssuesSubmitForEventBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    issue_url: object

@bp.api_route('/test/{test_id}/run/{run_id}/issues/event/{event_id}/submit', methods=['POST'], name='api.testrun_api.issues_submit_for_event', dependencies=[Depends(require_login)], response_model=None)
def issues_submit_for_event(request: Request, test_id: UUID, run_id: UUID, event_id: UUID, *, body_data: IssuesSubmitForEventBody=Body(...)):
    body_data = body_data.model_dump()
    run_id = str(run_id) if run_id is not None else None
    event_id = str(event_id) if event_id is not None else None
    test_id = str(test_id) if test_id is not None else None
    validate_parameter(test_id, UUID, 'test_id')
    validate_parameter(event_id, UUID, 'event_id')
    validate_parameter(run_id, UUID, 'run_id')
    validate_json_content(request)
    payload = body_data
    service = IssueService()
    submit_result = service.submit_for_sct_event(issue_url=payload['issue_url'], test_id=UUID(test_id), event_id=UUID(event_id), run_id=UUID(run_id), request=request)
    return {'status': 'ok', 'response': submit_result}

@bp.api_route('/issues/get', methods=['GET', 'HEAD'], name='api.testrun_api.issues_get', dependencies=[Depends(require_login)], response_model=None)
def issues_get(request: Request, *, query_filterKey: str | None=Query(..., alias='filterKey'), query_id: UUID | None=Query(..., alias='id'), query_aggregateByIssue: int | None=Query(None, alias='aggregateByIssue'), query_productVersion: str | None=Query(None, alias='productVersion'), query_includeNoVersion: int | None=Query(0, alias='includeNoVersion')):
    query_aggregateByIssue = str(query_aggregateByIssue) if query_aggregateByIssue is not None else None
    query_includeNoVersion = str(query_includeNoVersion) if query_includeNoVersion is not None else None
    query_id = str(query_id) if query_id is not None else None
    validate_parameter(query_id, UUID, 'query_id')
    validate_parameter(query_includeNoVersion, int, 'query_includeNoVersion')
    validate_parameter(query_aggregateByIssue, int, 'query_aggregateByIssue')
    filter_key = query_filterKey
    if not filter_key:
        raise Exception('Filter key not provided in the request')
    key_value = query_id
    if not key_value:
        raise Exception("Id wasn't provided in the request")
    key_value = UUID(key_value)
    aggregate_by_issue = query_aggregateByIssue
    aggregate_by_issue = bool(int(aggregate_by_issue)) if aggregate_by_issue else False
    product_version = query_productVersion or None
    include_no_version = bool(int(query_includeNoVersion))
    service = IssueService()
    issues = service.get(filter_key=filter_key, filter_id=key_value, aggregate_by_issue=aggregate_by_issue, product_version=product_version, include_no_version=include_no_version)
    return {'status': 'ok', 'response': issues}

class IssuesDeleteBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    issue_id: object
    run_id: object

@bp.api_route('/issues/delete', methods=['POST'], name='api.testrun_api.issues_delete', dependencies=[Depends(require_login)], response_model=None)
def issues_delete(request: Request, *, body_data: IssuesDeleteBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    service = IssueService()
    result = service.delete(issue_id=payload['issue_id'], run_id=payload['run_id'], request=request)
    return {'status': 'ok', 'response': result}

@bp.api_route('/run/{run_id}/comments', methods=['GET', 'HEAD'], name='api.testrun_api.get_testrun_comments', dependencies=[Depends(require_login)], response_model=None)
def get_testrun_comments(request: Request, run_id: UUID):
    run_id = str(run_id) if run_id is not None else None
    validate_parameter(run_id, UUID, 'run_id')
    service = TestRunService()
    comments = service.get_run_comments(run_id=UUID(run_id))
    return {'status': 'ok', 'response': comments}

@bp.api_route('/run/{run_id}/pytest/results', methods=['GET', 'HEAD'], name='api.testrun_api.get_testrun_pytest_results', dependencies=[Depends(require_login)], response_model=None)
def get_testrun_pytest_results(request: Request, run_id: UUID):
    run_id = str(run_id) if run_id is not None else None
    validate_parameter(run_id, UUID, 'run_id')
    service = TestRunService()
    res = service.get_pytest_run_results(run_id=UUID(run_id))
    return {'status': 'ok', 'response': res}

@bp.api_route('/comment/{comment_id}/get', methods=['GET', 'HEAD'], name='api.testrun_api.get_single_comment', dependencies=[Depends(require_login)], response_model=None)
def get_single_comment(request: Request, comment_id: UUID):
    comment_id = str(comment_id) if comment_id is not None else None
    validate_parameter(comment_id, UUID, 'comment_id')
    service = TestRunService()
    comment = service.get_run_comment(comment_id=UUID(comment_id))
    return {'status': 'ok', 'response': comment}

class SubmitTestrunCommentBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    mentions: object
    message: object
    reactions: object

@bp.api_route('/test/{test_id}/run/{run_id}/comments/submit', methods=['POST'], name='api.testrun_api.submit_testrun_comment', dependencies=[Depends(require_login)], response_model=None)
def submit_testrun_comment(request: Request, test_id: UUID, run_id: UUID, *, body_data: SubmitTestrunCommentBody=Body(...)):
    body_data = body_data.model_dump()
    run_id = str(run_id) if run_id is not None else None
    test_id = str(test_id) if test_id is not None else None
    validate_parameter(test_id, UUID, 'test_id')
    validate_parameter(run_id, UUID, 'run_id')
    validate_json_content(request)
    payload = body_data
    service = TestRunService()
    result = service.post_run_comment(test_id=UUID(test_id), run_id=UUID(run_id), message=payload['message'], reactions=payload['reactions'], mentions=payload['mentions'], request=request)
    return {'status': 'ok', 'response': result}

class TestRunUpdateCommentBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    mentions: object
    message: object
    reactions: object

@bp.api_route('/test/{test_id}/run/{run_id}/comment/{comment_id}/update', methods=['POST'], name='api.testrun_api.test_run_update_comment', dependencies=[Depends(require_login)], response_model=None)
def test_run_update_comment(request: Request, test_id: UUID, run_id: UUID, comment_id: UUID, *, body_data: TestRunUpdateCommentBody=Body(...)):
    body_data = body_data.model_dump()
    comment_id = str(comment_id) if comment_id is not None else None
    run_id = str(run_id) if run_id is not None else None
    test_id = str(test_id) if test_id is not None else None
    validate_parameter(test_id, UUID, 'test_id')
    validate_parameter(run_id, UUID, 'run_id')
    validate_parameter(comment_id, UUID, 'comment_id')
    validate_json_content(request)
    payload = body_data
    service = TestRunService()
    result = service.update_run_comment(test_id=UUID(test_id), run_id=UUID(run_id), comment_id=UUID(comment_id), message=payload['message'], reactions=payload['reactions'], mentions=payload['mentions'], request=request)
    return {'status': 'ok', 'response': result}

@bp.api_route('/test/{test_id}/run/{run_id}/comment/{comment_id}/delete', methods=['POST'], name='api.testrun_api.test_run_delete_comment', dependencies=[Depends(require_login)], response_model=None)
def test_run_delete_comment(request: Request, test_id: UUID, run_id: UUID, comment_id: UUID):
    comment_id = str(comment_id) if comment_id is not None else None
    run_id = str(run_id) if run_id is not None else None
    test_id = str(test_id) if test_id is not None else None
    validate_parameter(test_id, UUID, 'test_id')
    validate_parameter(run_id, UUID, 'run_id')
    validate_parameter(comment_id, UUID, 'comment_id')
    service = TestRunService()
    result = service.delete_run_comment(test_id=UUID(test_id), run_id=UUID(run_id), comment_id=UUID(comment_id), request=request)
    return {'status': 'ok', 'response': result}

@bp.api_route('/terminate_stuck_runs', methods=['POST'], name='api.testrun_api.sct_terminate_stuck_runs', dependencies=[Depends(require_login)], response_model=None)
def sct_terminate_stuck_runs(request: Request):
    result = TestRunService().terminate_stuck_runs(request=request)
    return {'status': 'ok', 'response': {'total': result}}

class IgnoreJobsBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    reason: object
    testId: object

@bp.api_route('/ignore_jobs', methods=['POST'], name='api.testrun_api.ignore_jobs', dependencies=[Depends(require_login)], response_model=None)
def ignore_jobs(request: Request, *, body_data: IgnoreJobsBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    service = TestRunService()
    result = service.ignore_jobs(test_id=UUID(payload['testId']), reason=payload['reason'], request=request)
    return {'status': 'ok', 'response': {'affectedJobs': result}}

@bp.api_route('/get_runs_by_test_id_run_id', methods=['POST'], name='api.testrun_api.get_runs_by_test_id_run_id', dependencies=[Depends(require_login)], response_model=None)
def get_runs_by_test_id_run_id(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload: list[tuple[UUID, UUID]] = body_data
    service = TestRunService()
    result = service.resolve_run_build_id_and_number_multiple(payload)
    return {'status': 'ok', 'response': {'runs': result}}

class GetJenkinsJobParamsBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    buildId: object
    buildNumber: object

@bp.api_route('/jenkins/params', methods=['POST'], name='api.testrun_api.get_jenkins_job_params', dependencies=[Depends(require_login)], response_model=None)
def get_jenkins_job_params(request: Request, *, body_data: GetJenkinsJobParamsBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    service = JenkinsService()
    result = service.retrieve_job_parameters(build_id=payload['buildId'], build_number=payload['buildNumber'], from_defaults=payload.get('fromDefaults', False))
    return {'status': 'ok', 'response': {'parameters': result}}

class BuildJenkinsJobBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    buildId: object
    parameters: object

@bp.api_route('/jenkins/build', methods=['POST'], name='api.testrun_api.build_jenkins_job', dependencies=[Depends(require_login)], response_model=None)
def build_jenkins_job(request: Request, *, body_data: BuildJenkinsJobBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    service = JenkinsService()
    try:
        test = ArgusTest.get(build_system_id=payload['buildId'])
    except DocumentNotFound:
        test = None
    if test and test.plugin_name == 'scylla-cluster-tests':
        JenkinsService.validate_sct_version_source(payload['parameters'])
    result = service.build_job(build_id=payload['buildId'], params=payload['parameters'], request=request)
    response = {'queueItem': result}
    if payload.get('includeBuildNumber'):
        next_build_number = service.next_build_number(build_id=payload['buildId'])
        if next_build_number > 0:
            response['nextBuildNumber'] = next_build_number
    return {'status': 'ok', 'response': response}

@bp.api_route('/jenkins/queue_info', methods=['GET', 'HEAD'], name='api.testrun_api.get_queue_info', dependencies=[Depends(require_login)], response_model=None)
def get_queue_info(request: Request, *, query_queueItem: int | None=Query(..., alias='queueItem')):
    query_queueItem = str(query_queueItem) if query_queueItem is not None else None
    validate_parameter(query_queueItem, int, 'query_queueItem')
    queue_item = query_queueItem
    if not queue_item:
        raise Exception('No queueItem provided')
    service = JenkinsService()
    result = service.get_queue_info(int(queue_item))
    return {'status': 'ok', 'response': {'queueItem': result}}

@bp.api_route('/jenkins/clone/targets', methods=['GET', 'HEAD'], name='api.testrun_api.get_clone_targets', dependencies=[Depends(require_login)], response_model=None)
def get_clone_targets(request: Request, *, query_testId: str | None=Query(..., alias='testId')):
    test_id = query_testId
    if not test_id:
        raise Exception('No testId provided')
    service = JenkinsService()
    result = service.get_releases_for_clone(test_id)
    return {'status': 'ok', 'response': {'targets': result}}

@bp.api_route('/jenkins/clone/groups', methods=['GET', 'HEAD'], name='api.testrun_api.get_groups_for_target', dependencies=[Depends(require_login)], response_model=None)
def get_groups_for_target(request: Request, *, query_targetId: str | None=Query(..., alias='targetId')):
    target_id = query_targetId
    if not target_id:
        raise Exception('No targetId provided')
    service = JenkinsService()
    result = service.get_groups_for_release(target_id)
    return {'status': 'ok', 'response': {'groups': result}}

class CloneJenkinsJobBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    advancedSettings: object
    currentTestId: object
    group: object
    newName: object
    target: object

@bp.api_route('/jenkins/clone/create', methods=['POST'], name='api.testrun_api.clone_jenkins_job', dependencies=[Depends(require_login)], response_model=None)
def clone_jenkins_job(request: Request, *, body_data: CloneJenkinsJobBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    service = JenkinsService()
    result = service.clone_job(current_test_id=payload['currentTestId'], new_name=payload['newName'], target=payload['target'], group=payload['group'], advanced_settings=payload['advancedSettings'])
    return {'status': 'ok', 'response': result}

class CloneBuildJenkinsJobBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    buildId: object
    parameters: object

@bp.api_route('/jenkins/clone/build', methods=['POST'], name='api.testrun_api.clone_build_jenkins_job', dependencies=[Depends(require_login)], response_model=None)
def clone_build_jenkins_job(request: Request, *, body_data: CloneBuildJenkinsJobBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    service = JenkinsService()
    result = service.clone_build_job(build_id=payload['buildId'], params=payload['parameters'], request=request)
    return {'status': 'ok', 'response': result}

@bp.api_route('/jenkins/clone/settings', methods=['GET', 'HEAD'], name='api.testrun_api.get_clone_job_advanced_settings', dependencies=[Depends(require_login)], response_model=None)
def get_clone_job_advanced_settings(request: Request, *, query_buildId: str | None=Query(..., alias='buildId')):
    build_id = query_buildId
    if not build_id:
        raise Exception('No testId provided')
    service = JenkinsService()
    result = service.get_advanced_settings(build_id)
    return {'status': 'ok', 'response': result}

class SetJobSettingsBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    buildId: object
    settings: object

@bp.api_route('/jenkins/clone/settings/change', methods=['POST'], name='api.testrun_api.set_job_settings', dependencies=[Depends(require_login)], response_model=None)
def set_job_settings(request: Request, *, body_data: SetJobSettingsBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    service = JenkinsService()
    test = ArgusTest.get(build_system_id=payload['buildId'])
    result = service.adjust_job_settings(build_id=test.build_system_id, plugin_name=test.plugin_name, settings=payload['settings'])
    return {'status': 'ok', 'response': result}

class CloneValidateNewSettingsBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    buildId: object
    newSettings: object

@bp.api_route('/jenkins/clone/settings/validate', methods=['POST'], name='api.testrun_api.clone_validate_new_settings', dependencies=[Depends(require_login)], response_model=None)
def clone_validate_new_settings(request: Request, *, body_data: CloneValidateNewSettingsBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    service = JenkinsService()
    result = service.verify_job_settings(build_id=payload['buildId'], new_settings=payload['newSettings'])
    return {'status': 'ok', 'response': result}

@bp.api_route('/pytest/{test_name}/results', methods=['GET', 'HEAD'], name='api.testrun_api.get_pytest_test_results', dependencies=[Depends(require_login)], response_model=None)
def get_pytest_test_results(request: Request, test_name: str, *, query_before: str | None=Query(None, alias='before'), query_after: str | None=Query(None, alias='after')):
    before = query_before
    after = query_after
    result = TestRunService().get_pytest_test_results(test_name=test_name, before=before, after=after)
    return {'status': 'ok', 'response': result}

@bp.api_route('/pytest/{test_name}/stats/{field_name}/{aggr_function}', methods=['GET', 'HEAD'], name='api.testrun_api.get_pytest_test_field_stats', dependencies=[Depends(require_login)], response_model=None)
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
bp.routes.sort(key=lambda r: ('{path:path}' in getattr(r, 'path', ''), sum((1 for c in getattr(r, 'path', '') if c == '{')), -len(getattr(r, 'path', ''))))

@bp.get('/testrun/{filename:path}', name='api.testrun_api.static', response_model=None)
def legacy_testrun_file(request: Request, filename: str):
    return {'status': 'error', 'response': {'arguments': [], 'exception': 'NotFound', 'message': '404 Not Found: The requested URL was not found on the server. If you entered the URL manually please check your spelling and try again.', 'trace_id': __import__('uuid').uuid4().hex}}
