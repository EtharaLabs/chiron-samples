from argus.backend.http import required_form_value
from pydantic import BaseModel, ConfigDict
from fastapi import APIRouter, Request, Query, Form, Depends
from starlette.responses import Response
from argus.backend.util.config import Config
from argus.backend.http import render_template, flash, url_for, redirect_response, require_login
import logging
import datetime
import json
import logging
from uuid import UUID
from argus.backend.controller.notifications import bp as notifications_bp
from argus.backend.controller.team_ui import bp as teams_bp
from argus.backend.error_handlers import handle_profile_exception, handle_view_not_found
from argus.backend.service.argus_service import ArgusService
from argus.backend.models.web import ArgusRelease, WebFileStorage
from argus.backend.service.testrun import TestRunService
from argus.backend.service.planner_service import PlanningService
from argus.backend.service.user import UserService, UserServiceException
from argus.backend.service.views import UserViewException, UserViewService
LOGGER = logging.getLogger(__name__)
from argus.backend.http import ArgusRoute
bp = APIRouter(route_class=ArgusRoute, prefix='')
bp.include_router(notifications_bp)
bp.include_router(teams_bp)

@bp.api_route('/test_runs', methods=['GET', 'HEAD'], name='main.test_runs', dependencies=[Depends(require_login)], response_model=None)
def test_runs(request: Request):
    return render_template(request, 'test_runs.html.j2')

@bp.api_route('/test_run/{run_id}', methods=['GET', 'HEAD'], name='main.test_run', dependencies=[Depends(require_login)], response_model=None)
def test_run(request: Request, run_id: str):
    return render_template(request, 'test_run.html.j2', id=run_id)

@bp.api_route('/test/{test_id}/runs', methods=['GET', 'HEAD'], name='main.runs', dependencies=[Depends(require_login)], response_model=None)
def runs(request: Request, test_id: str, *, query_additionalRuns__: list[str]=Query([], alias='additionalRuns[]')):
    additional_runs = query_additionalRuns__
    return render_template(request, 'standalone_test_with_runs.html.j2', test_id=test_id, additional_runs=additional_runs)

@bp.api_route('/tests/{plugin_name}/{run_id}', methods=['GET', 'HEAD'], name='main.get_run_by_plugin', dependencies=[Depends(require_login)], response_model=None)
@bp.api_route('/tests/{plugin_name}/{run_id}/{tab}', methods=['GET', 'HEAD'], name='main.get_run_by_plugin', dependencies=[Depends(require_login)], response_model=None)
def get_run_by_plugin(request: Request, plugin_name: str, run_id: str, *, tab: str='details'):
    try:
        run_id = UUID(run_id)
    except ValueError:
        flash(request, message=f'Invalid UUID: {run_id}', category='error')
        return redirect_response(url_for(request, 'main.error', type=404))
    run = TestRunService().get_run(plugin_name, run_id)
    if not run:
        flash(request, f'Run {plugin_name}/{run_id} not found.', 'error')
        return redirect_response(url_for(request, 'main.error', type=404))
    return render_template(request, 'run_view_by_plugin.html.j2', run=run, tab=tab)

@bp.api_route('/test/{build_id:path}/{build_number:int}', methods=['GET', 'HEAD'], name='main.get_run_by_build', dependencies=[Depends(require_login)], response_model=None)
@bp.api_route('/test/{build_id:path}/{build_number:int}/{tab}', methods=['GET', 'HEAD'], name='main.get_run_by_build', dependencies=[Depends(require_login)], response_model=None)
def get_run_by_build(request: Request, build_id: str, build_number: int, *, tab: str='details'):
    run = TestRunService().get_run_by_build_number(build_id, build_number)
    if not run:
        flash(request, f'Run {build_id} #{build_number} not found.', 'error')
        return redirect_response(url_for(request, 'main.error', type=404))
    return render_template(request, 'run_view_by_plugin.html.j2', run=run, tab=tab)

@bp.api_route('/', methods=['GET', 'HEAD'], name='main.home', dependencies=[], response_model=None)
def home(request: Request):
    return redirect_response(url_for(request, 'main.run_dashboard'))

@bp.api_route('/run_dashboard', methods=['GET', 'HEAD'], name='main.run_dashboard', dependencies=[Depends(require_login)], response_model=None)
@bp.api_route('/workspace', methods=['GET', 'HEAD'], name='main.run_dashboard', dependencies=[Depends(require_login)], response_model=None)
def run_dashboard(request: Request):
    return render_template(request, 'dashboard.html.j2')

@bp.api_route('/releases', methods=['GET', 'HEAD'], name='main.releases', dependencies=[Depends(require_login)], response_model=None)
def releases(request: Request):
    service = ArgusService()
    all_releases = service.get_releases()
    return render_template(request, 'releases.html.j2', releases=all_releases)

@bp.api_route('/views', methods=['GET', 'HEAD'], name='main.views', dependencies=[Depends(require_login)], response_model=None)
def views(request: Request):
    service = UserViewService()
    all_views = service.get_all_views()
    return render_template(request, 'views.html.j2', views=sorted(all_views, key=lambda view: view.created or datetime.datetime.fromtimestamp(0), reverse=True))

@bp.api_route('/view/{view_name}', methods=['GET', 'HEAD'], name='main.view_dashboard', dependencies=[Depends(require_login)], response_model=None)
def view_dashboard(request: Request, view_name: str):
    service = UserViewService()
    view = service.get_view_by_name(view_name=view_name)
    data_json = view
    view.widget_settings = json.loads(view.widget_settings)
    return render_template(request, 'view_dashboard.html.j2', data=data_json)

@bp.api_route('/plan/{plan_id}', methods=['GET', 'HEAD'], name='main.plan_dashboard', dependencies=[Depends(require_login)], response_model=None)
def plan_dashboard(request: Request, plan_id: str):
    service = PlanningService()
    plan = service.get_plan(plan_id=plan_id)
    data_json = plan
    return render_template(request, 'plan_dashboard.html.j2', data=data_json)

@bp.api_route('/alert_debug', methods=['GET', 'HEAD'], name='main.alert_debug', dependencies=[Depends(require_login)], response_model=None)
def alert_debug(request: Request, *, query_type: str | None=Query('success', alias='type'), query_message: str | None=Query('No message provided', alias='message')):
    alert_type = query_type
    message = query_message
    flash(request, message=message, category=alert_type)
    return render_template(request, 'flash_debug.html.j2')

@bp.api_route('/dashboard/{release_name:path}', methods=['GET', 'HEAD'], name='main.release_dashboard', dependencies=[Depends(require_login)], response_model=None)
def release_dashboard(request: Request, release_name: str):
    service = ArgusService()
    release, release_groups, release_tests = service.get_data_for_release_dashboard(release_name=release_name)
    data_json = {'release': release.model_dump(), 'groups': [group.model_dump() for group in release_groups], 'tests': [test.model_dump() for test in release_tests]}
    return render_template(request, 'release_dashboard.html.j2', release_name=release_name, data=data_json)

@bp.api_route('/release/{name}/scheduler', methods=['GET', 'HEAD'], name='main.release_scheduler', dependencies=[Depends(require_login)], response_model=None)
def release_scheduler(request: Request, name: str):
    service = ArgusService()
    release, release_groups, release_tests = service.get_data_for_release_dashboard(release_name=name)
    data_json = {'release': release.model_dump(), 'groups': [group.model_dump() for group in release_groups], 'tests': [test.model_dump() for test in release_tests]}
    return render_template(request, 'release_schedule.html.j2', release_name=name, data=data_json)

@bp.api_route('/release/by-id/{id}/planner', methods=['GET', 'HEAD'], name='main.release_planner_by_id', dependencies=[Depends(require_login)], response_model=None)
def release_planner_by_id(request: Request, id: str):
    release = ArgusRelease.get(id=UUID(id))
    return redirect_response(url_for(request, 'main.release_planner', name=release.name))

@bp.api_route('/release/{name}/planner', methods=['GET', 'HEAD'], name='main.release_planner', dependencies=[Depends(require_login)], response_model=None)
def release_planner(request: Request, name: str):
    service = PlanningService()
    planner_data = service.release_planner(name, request=request)
    return render_template(request, 'release_planner.html.j2', release_name=planner_data['release'].name, planner_data=planner_data)

@bp.api_route('/release/{name}/duty', methods=['GET', 'HEAD'], name='main.duty_planner', dependencies=[Depends(require_login)], response_model=None)
def duty_planner(request: Request, name: str):
    service = ArgusService()
    release, release_groups, release_tests = service.get_data_for_release_dashboard(release_name=name)
    data_json = {'release': release.model_dump(), 'groups': [group.model_dump() for group in release_groups], 'tests': [test.model_dump() for test in release_tests]}
    return render_template(request, 'duty_planner.html.j2', release_name=name, data=data_json)

@bp.api_route('/error/', methods=['GET', 'HEAD'], name='main.error', dependencies=[], response_model=None)
def error(request: Request, *, query_type: str | int | bool | None=Query(400, alias='type')):
    return render_template(request, 'error.html.j2', type=query_type)

@bp.api_route('/profile/', methods=['GET', 'HEAD'], name='main.profile', dependencies=[Depends(require_login)], response_model=None)
def profile(request: Request):
    first_run = request.session.pop('first_run_info', None)
    token_generated = request.session.pop('token_generated', None)
    return render_template(request, 'profile.html.j2', first_run=first_run, token_generated=token_generated)

@bp.api_route('/profile/create', methods=('GET', 'POST', 'HEAD'), name='main.profile_user_create', dependencies=[], response_model=None)
def profile_user_create(request: Request, *, form_email: str | None=Form(None, alias='email'), form_username: str | None=Form(None, alias='username'), form_full_name: str | None=Form(None, alias='full_name')):
    if not request.session.get('registration_allowed', False):
        raise UserServiceException('Registration is not allowed at the moment.')
    result = {}
    if request.method == 'POST':
        if request.session.get('lock_user_email') and form_email != request.session.get('oauth_email'):
            raise UserServiceException('Email changed while being locked to oauth one.')
        result = UserService().create_user(username=required_form_value(request, 'username'), email=required_form_value(request, 'email'), full_name=required_form_value(request, 'full_name'), request=request)
        if result['created']:
            request.session.clear()
            request.session['user_id'] = str(result['user'].id)
            request.session['first_run_info'] = {'password': result['temp_password'], 'first_login': True}
            return redirect_response(url_for(request, 'main.profile'))
    return render_template(request, 'create_user.html.j2', feedback=result.get('form_feedback', {}))

@bp.api_route('/profile/oauth/github', methods=['GET', 'HEAD'], name='main.profile_oauth_github_callback', dependencies=[], response_model=None)
def profile_oauth_github_callback(request: Request, *, query_state: str | None=Query('', alias='state'), query_code: str | None=Query('WTF', alias='code')):
    req_state = query_state
    if req_state != request.session['csrf_token']:
        return redirect_response(url_for(request, 'main.error', type=403))
    req_code = query_code
    service = UserService()
    try:
        first_run_info = service.github_callback(req_code, request=request)
    except Exception as exc:
        LOGGER.error('An error occured in callback', exc_info=True)
        flash(request, message=exc.args[0], category='error')
        return redirect_response(url_for(request, 'main.error', type=403))
    if first_run_info:
        request.session['first_run_info'] = first_run_info
    if (path := request.session.pop('redirect_target')):
        return redirect_response(path)
    return redirect_response(url_for(request, 'main.profile'))

@bp.api_route('/storage/picture/{picture_id}', methods=['GET', 'HEAD'], name='main.get_picture', dependencies=[Depends(require_login)], response_model=None)
def get_picture(request: Request, picture_id: str):
    try:
        picture = WebFileStorage.get(id=UUID(picture_id))
        with open(picture.filepath, 'rb') as file:
            content = file.read()
        return Response(content, media_type='image/*')
    except FileNotFoundError:
        return Response('404 NOT FOUND', status_code=404, media_type='text/plain')

@bp.api_route('/profile/update/picture', methods=['POST'], name='main.upload_file', dependencies=[Depends(require_login)], response_model=None)
def upload_file(request: Request):
    req_file = request.state.form.get('filedata')
    picture_data = req_file.file.read()
    picture_name = req_file.filename
    if not req_file.content_type.startswith('image/'):
        flash(request, message=f'Expected image/*, got {req_file.content_type}', category='error')
        return redirect_response(url_for(request, 'main.profile'))
    if not picture_data:
        flash(request, message='No picture provided', category='error')
        return redirect_response(url_for(request, 'main.profile'))
    service = UserService()
    filename, filepath = service.save_profile_picture_to_disk(picture_name, picture_data, request.state.user.username)
    service.update_profile_picture(filename, filepath, request=request)
    return redirect_response(url_for(request, 'main.profile'))

@bp.api_route('/profile/update/name', methods=['POST'], name='main.update_full_name', dependencies=[Depends(require_login)], response_model=None)
def update_full_name(request: Request, *, form_new_name: str | None=Form(None, alias='new_name')):
    new_name = form_new_name
    if not new_name:
        flash(request, message='Incorrect new name', category='error')
    else:
        service = UserService()
        service.update_name(request.state.user, new_name)
        flash(request, 'Successfully changed name!', category='success')
    return redirect_response(url_for(request, 'main.profile'))

@bp.api_route('/profile/update/username', methods=['POST'], name='main.update_user_name', dependencies=[Depends(require_login)], response_model=None)
def update_user_name(request: Request, *, form_new_username: str | None=Form(None, alias='new_username')):
    new_username = form_new_username
    if not new_username:
        flash(request, message='Missing username in payload', category='error')
    else:
        service = UserService()
        service.change_username(request.state.user, new_username)
        flash(request, 'Successfully changed username!', category='success')
    return redirect_response(url_for(request, 'main.profile'))

@bp.api_route('/profile/update/email', methods=['POST'], name='main.update_email', dependencies=[Depends(require_login)], response_model=None)
def update_email(request: Request, *, form_new_email: str | None=Form(None, alias='new_email')):
    new_email = form_new_email
    if not request.session.get('original_user') and (not request.state.user.is_admin()):
        flash(request, 'Not authorized to change email.')
        return redirect_response(url_for(request, 'main.profile'))
    if not new_email:
        flash(request, 'Incorrect new email', category='error')
    else:
        service = UserService()
        service.update_email(request.state.user, new_email, request=request)
        flash(request, 'Successfully changed email!', category='success')
    return redirect_response(url_for(request, 'main.profile'))

@bp.api_route('/profile/update/password', methods=['POST'], name='main.update_password', dependencies=[Depends(require_login)], response_model=None)
def update_password(request: Request, *, form_old_password: str | None=Form(None, alias='old_password'), form_new_password: str | None=Form(None, alias='new_password'), form_new_password_confirm: str | None=Form(None, alias='new_password_confirm')):
    old_password = form_old_password
    new_password = form_new_password
    new_password_confirm = form_new_password_confirm
    if not old_password:
        flash(request, "Old password wasn't provided", category='error')
        return redirect_response(url_for(request, 'main.profile'))
    if not new_password:
        flash(request, "New password wasn't provided", category='error')
        return redirect_response(url_for(request, 'main.profile'))
    if not new_password == new_password_confirm:
        flash(request, "New password doesn't match confirmation!", category='error')
        return redirect_response(url_for(request, 'main.profile'))
    service = UserService()
    try:
        service.update_password(request.state.user, old_password=old_password, new_password=new_password, request=request)
    except Exception:
        flash(request, 'Old password is incorrect', category='error')
        return redirect_response(url_for(request, 'main.profile'))
    flash(request, 'Successfully changed password!')
    return redirect_response(url_for(request, 'main.profile'))

@bp.api_route('/profile/jobs', methods=['GET', 'HEAD'], name='main.profile_jobs', dependencies=[Depends(require_login)], response_model=None)
def profile_jobs(request: Request):
    return render_template(request, 'profile_jobs.html.j2')

@bp.api_route('/profile/schedules', methods=['GET', 'HEAD'], name='main.profile_schedules', dependencies=[Depends(require_login)], response_model=None)
def profile_schedules(request: Request):
    service = ArgusService()
    schedules = service.get_schedules_for_user(request.state.user)
    return render_template(request, 'profile_schedules.html.j2', schedules=schedules)
bp.routes.sort(key=lambda r: ('{path:path}' in getattr(r, 'path', ''), sum((1 for c in getattr(r, 'path', '') if c == '{')), -len(getattr(r, 'path', ''))))
