import datetime
import json
import logging
from uuid import UUID

from fastapi import APIRouter, File, Form, Query, Request, UploadFile
from starlette.responses import Response

from argus.backend.context import get_current_user
from argus.backend.controller.notifications import bp as notifications_bp
from argus.backend.controller.team_ui import bp as teams_bp
from argus.backend.error_handlers import abort
from argus.backend.models.web import ArgusRelease, WebFileStorage
from argus.backend.responses import HTML_MEDIA_TYPE, redirect
from argus.backend.routing import READ_METHODS, attach
from argus.backend.service.argus_service import ArgusService
from argus.backend.service.testrun import TestRunService
from argus.backend.service.planner_service import PlanningService
from argus.backend.service.user import UserService, UserServiceException, login_required
from argus.backend.service.views import UserViewService
from argus.backend.session import flash
from argus.backend.templating import render_template
from argus.backend.urls import url_path_for

LOGGER = logging.getLogger(__name__)

bp = APIRouter()


@bp.api_route("/test_runs", methods=READ_METHODS, name="main.test_runs",
              dependencies=[login_required()])
def test_runs(request: Request) -> Response:
    return render_template(request, "test_runs.html.j2")


@bp.api_route("/test_run/{run_id}", methods=READ_METHODS, name="main.test_run",
              dependencies=[login_required()])
def test_run(request: Request, run_id: str) -> Response:
    return render_template(request, "test_run.html.j2", id=run_id)


@bp.api_route("/test/{test_id}/runs", methods=READ_METHODS, name="main.runs",
              dependencies=[login_required()])
def runs(request: Request, test_id: str, additional_runs: list[str] = Query(default=[], alias="additionalRuns[]")) -> Response:
    return render_template(request, "standalone_test_with_runs.html.j2", test_id=test_id, additional_runs=additional_runs)


@bp.api_route("/tests/{plugin_name}/{run_id}", methods=READ_METHODS, name="main.get_run_by_plugin",
              dependencies=[login_required()])
@bp.api_route("/tests/{plugin_name}/{run_id}/{tab}", methods=READ_METHODS, name="main.get_run_by_plugin",
              dependencies=[login_required()])
def get_run_by_plugin(request: Request, plugin_name: str, run_id: str, tab: str = "details") -> Response:
    try:
        run_uuid = UUID(run_id)
    except ValueError:
        flash(request, message=f"Invalid UUID: {run_id}", category="error")
        return redirect(url_path_for("main.error", type=404))
    run = TestRunService().get_run(plugin_name, run_uuid)
    if not run:
        flash(request, f"Run {plugin_name}/{run_id} not found.", "error")
        return redirect(url_path_for("main.error", type=404))
    return render_template(request, "run_view_by_plugin.html.j2", run=run, tab=tab)


@bp.api_route("/test/{build_id:path}/{build_number:int}", methods=READ_METHODS, name="main.get_run_by_build",
              dependencies=[login_required()])
@bp.api_route("/test/{build_id:path}/{build_number:int}/{tab}", methods=READ_METHODS, name="main.get_run_by_build",
              dependencies=[login_required()])
def get_run_by_build(request: Request, build_id: str, build_number: int, tab: str = "details") -> Response:
    # Resolve a run from its build_system_id + Jenkins build number. This gives
    # a stable, clickable link that can be produced the moment a build starts —
    # even during the brief window before its run_id exists — and resolves once
    # the run has been reported to Argus.
    run = TestRunService().get_run_by_build_number(build_id, build_number)
    if not run:
        flash(request, f"Run {build_id} #{build_number} not found.", "error")
        return redirect(url_path_for("main.error", type=404))
    return render_template(request, "run_view_by_plugin.html.j2", run=run, tab=tab)


@bp.api_route("/", methods=READ_METHODS, name="main.home")
def home() -> Response:
    return redirect(url_path_for("main.run_dashboard"))


@bp.api_route("/run_dashboard", methods=READ_METHODS, name="main.run_dashboard",
              dependencies=[login_required()])
@bp.api_route("/workspace", methods=READ_METHODS, name="main.run_dashboard",
              dependencies=[login_required()])
def run_dashboard(request: Request) -> Response:
    return render_template(request, 'dashboard.html.j2')


@bp.api_route("/releases", methods=READ_METHODS, name="main.releases",
              dependencies=[login_required()])
def releases(request: Request) -> Response:
    service = ArgusService()
    all_releases = service.get_releases()
    return render_template(request, "releases.html.j2", releases=all_releases)


@bp.api_route("/views", methods=READ_METHODS, name="main.views",
              dependencies=[login_required()])
def views(request: Request) -> Response:
    service = UserViewService()
    all_views = service.get_all_views()
    return render_template(request, "views.html.j2", views=sorted(all_views, key=lambda view: view.created or datetime.datetime.fromtimestamp(0), reverse=True))


@bp.api_route("/view/{view_name}", methods=READ_METHODS, name="main.view_dashboard",
              dependencies=[login_required()])
def view_dashboard(request: Request, view_name: str) -> Response:
    service = UserViewService()
    view = service.get_view_by_name(view_name=view_name)
    data_json = view
    view.widget_settings = json.loads(view.widget_settings)
    return render_template(request, "view_dashboard.html.j2", data=data_json)


@bp.api_route("/plan/{plan_id}", methods=READ_METHODS, name="main.plan_dashboard",
              dependencies=[login_required()])
def plan_dashboard(request: Request, plan_id: str) -> Response:
    service = PlanningService()
    plan = service.get_plan(plan_id=plan_id)
    data_json = plan
    return render_template(request, "plan_dashboard.html.j2", data=data_json)


@bp.api_route("/alert_debug", methods=READ_METHODS, name="main.alert_debug",
              dependencies=[login_required()])
def alert_debug(
    request: Request,
    type: str = Query("success"),
    message: str = Query("No message provided"),
) -> Response:
    flash(request, message=message, category=type)
    return render_template(request, "flash_debug.html.j2")


@bp.api_route("/dashboard/{release_name:path}", methods=READ_METHODS, name="main.release_dashboard",
              dependencies=[login_required()])
def release_dashboard(request: Request, release_name: str) -> Response:
    service = ArgusService()
    release, release_groups, release_tests = service.get_data_for_release_dashboard(
        release_name=release_name)
    data_json = {
        "release": release.model_dump(),
        "groups": [group.model_dump() for group in release_groups],
        "tests": [test.model_dump() for test in release_tests],
    }
    return render_template(request, "release_dashboard.html.j2", release_name=release_name, data=data_json)


@bp.api_route("/release/{name}/scheduler", methods=READ_METHODS, name="main.release_scheduler",
              dependencies=[login_required()])
def release_scheduler(request: Request, name: str) -> Response:
    service = ArgusService()
    release, release_groups, release_tests = service.get_data_for_release_dashboard(
        release_name=name)
    data_json = {
        "release": release.model_dump(),
        "groups": [group.model_dump() for group in release_groups],
        "tests": [test.model_dump() for test in release_tests],
    }
    return render_template(request, "release_schedule.html.j2", release_name=name, data=data_json)


@bp.api_route("/release/by-id/{id}/planner", methods=READ_METHODS, name="main.release_planner_by_id",
              dependencies=[login_required()])
def release_planner_by_id(id: str) -> Response:
    release = ArgusRelease.get(id=UUID(id))
    return redirect(url_path_for("main.release_planner", name=release.name))


@bp.api_route("/release/{name}/planner", methods=READ_METHODS, name="main.release_planner",
              dependencies=[login_required()])
def release_planner(request: Request, name: str) -> Response:
    service = PlanningService()
    planner_data = service.release_planner(name)
    return render_template(request, "release_planner.html.j2", release_name=planner_data["release"].name, planner_data=planner_data)


@bp.api_route("/release/{name}/duty", methods=READ_METHODS, name="main.duty_planner",
              dependencies=[login_required()])
def duty_planner(request: Request, name: str) -> Response:
    service = ArgusService()
    release, release_groups, release_tests = service.get_data_for_release_dashboard(
        release_name=name)
    data_json = {
        "release": release.model_dump(),
        "groups": [group.model_dump() for group in release_groups],
        "tests": [test.model_dump() for test in release_tests],
    }
    return render_template(request, "duty_planner.html.j2", release_name=name, data=data_json)


@bp.api_route("/error/", methods=READ_METHODS, name="main.error")
def error(request: Request, type: str = Query("400")) -> Response:
    return render_template(request, "error.html.j2", type=type)


@bp.api_route("/profile/", methods=READ_METHODS, name="main.profile",
              dependencies=[login_required()])
def profile(request: Request) -> Response:
    first_run = request.session.pop("first_run_info", None)
    token_generated = request.session.pop("token_generated", None)

    return render_template(request, "profile.html.j2", first_run=first_run, token_generated=token_generated)


def _assert_registration_allowed(request: Request) -> None:
    if not request.session.get("registration_allowed", False):
        raise UserServiceException("Registration is not allowed at the moment.")


@bp.api_route("/profile/create", methods=READ_METHODS, name="main.profile_user_create")
def profile_user_create(request: Request) -> Response:
    _assert_registration_allowed(request)
    return render_template(request, "create_user.html.j2", feedback={}, form={})


@bp.post("/profile/create", name="main.profile_user_create")
async def profile_user_create_submit(
    request: Request,
    username: str | None = Form(None),
    email: str | None = Form(None),
    full_name: str | None = Form(None),
    avatar: UploadFile | None = File(None),
) -> Response:
    _assert_registration_allowed(request)
    if request.session.get("lock_user_email") and email != request.session.get("oauth_email"):
        raise UserServiceException("Email changed while being locked to oauth one.")
    if username is None or email is None or full_name is None:
        raise abort(400)
    result = UserService().create_user(
        username=username, email=email, full_name=full_name,
        avatar=await avatar.read() if avatar is not None else None,
    )
    if result["created"]:
        request.session.clear()
        request.session["user_id"] = str(result["user"].id)
        request.session["first_run_info"] = {
            "password": result["temp_password"],
            "first_login": True
        }
        return redirect(url_path_for("main.profile"))

    return render_template(
        request, "create_user.html.j2",
        feedback=result.get("form_feedback", {}),
        form={"username": username, "email": email, "full_name": full_name},
    )


@bp.api_route("/profile/oauth/github", methods=READ_METHODS, name="main.profile_oauth_github_callback")
def profile_oauth_github_callback(
    request: Request,
    state: str = Query(""),
    code: str = Query("WTF"),
) -> Response:
    if state != request.session["csrf_token"]:
        return redirect(url_path_for("main.error", type=403))

    service = UserService()
    try:
        first_run_info = service.github_callback(code, request.session)
    except Exception as exc:
        LOGGER.error("An error occured in callback", exc_info=True)
        flash(request, message=exc.args[0], category="error")
        return redirect(url_path_for("main.error", type=403))
    if first_run_info:
        request.session["first_run_info"] = first_run_info

    if path := request.session.pop("redirect_target"):
        return redirect(path)
    return redirect(url_path_for("main.profile"))


@bp.api_route("/storage/picture/{picture_id}", methods=READ_METHODS, name="main.get_picture",
              dependencies=[login_required()])
def get_picture(picture_id: str) -> Response:
    try:
        picture = WebFileStorage.get(id=UUID(picture_id))
        with open(picture.filepath, "rb") as file:
            body = file.read()
        content_type = "image/*"
        status_code = 200
    except FileNotFoundError:
        status_code = 404
        content_type = "text/plain"
        body = b"404 NOT FOUND"

    return Response(
        content=body,
        status_code=status_code,
        headers={"Content-Type": content_type, "Cache-Control": "max-age=86400, public"},
    )


@bp.post("/profile/update/picture", name="main.upload_file", dependencies=[login_required()])
async def upload_file(request: Request, filedata: UploadFile | None = File(None)) -> Response:
    picture_data = await filedata.read()
    picture_name = filedata.filename
    if not filedata.content_type.startswith("image/"):
        flash(request,
              message=f"Expected image/*, got {filedata.content_type}", category="error")
        return redirect(url_path_for("main.profile"))
    if not picture_data:
        flash(request, message="No picture provided", category="error")
        return redirect(url_path_for("main.profile"))

    service = UserService()
    filename, filepath = service.save_profile_picture_to_disk(
        picture_name, picture_data, get_current_user().username)
    service.update_profile_picture(filename, filepath)

    return redirect(url_path_for("main.profile"))


@bp.post("/profile/update/name", name="main.update_full_name", dependencies=[login_required()])
def update_full_name(request: Request, new_name: str | None = Form(None)) -> Response:
    if not new_name:
        flash(request, message="Incorrect new name", category="error")
    else:
        service = UserService()
        service.update_name(get_current_user(), new_name)
        flash(request, "Successfully changed name!", category="success")
    return redirect(url_path_for("main.profile"))


@bp.post("/profile/update/username", name="main.update_user_name", dependencies=[login_required()])
def update_user_name(request: Request, new_username: str | None = Form(None)) -> Response:
    if not new_username:
        flash(request, message="Missing username in payload", category="error")
    else:
        service = UserService()
        service.change_username(get_current_user(), new_username)
        flash(request, "Successfully changed username!", category="success")
    return redirect(url_path_for("main.profile"))


@bp.post("/profile/update/email", name="main.update_email", dependencies=[login_required()])
def update_email(request: Request, new_email: str | None = Form(None)) -> Response:
    user = get_current_user()
    if not request.session.get("original_user") and not user.is_admin():
        flash(request, "Not authorized to change email.")
        return redirect(url_path_for("main.profile"))
    if not new_email:
        flash(request, "Incorrect new email", category="error")
    else:
        service = UserService()
        service.update_email(user, new_email)
        flash(request, "Successfully changed email!", category="success")
    return redirect(url_path_for("main.profile"))


@bp.post("/profile/update/password", name="main.update_password", dependencies=[login_required()])
def update_password(
    request: Request,
    old_password: str | None = Form(None),
    new_password: str | None = Form(None),
    new_password_confirm: str | None = Form(None),
) -> Response:
    if not old_password:
        flash(request, "Old password wasn't provided", category="error")
        return redirect(url_path_for("main.profile"))
    if not new_password:
        flash(request, "New password wasn't provided", category="error")
        return redirect(url_path_for("main.profile"))

    if not new_password == new_password_confirm:
        flash(request, "New password doesn't match confirmation!", category="error")
        return redirect(url_path_for("main.profile"))

    service = UserService()
    try:
        service.update_password(
            get_current_user(), old_password=old_password, new_password=new_password)
    except Exception:
        flash(request, "Old password is incorrect", category="error")
        return redirect(url_path_for("main.profile"))

    flash(request, "Successfully changed password!")
    return redirect(url_path_for("main.profile"))


@bp.api_route("/profile/jobs", methods=READ_METHODS, name="main.profile_jobs",
              dependencies=[login_required()])
def profile_jobs(request: Request) -> Response:
    return render_template(request, "profile_jobs.html.j2")


@bp.api_route("/profile/schedules", methods=READ_METHODS, name="main.profile_schedules",
              dependencies=[login_required()])
def profile_schedules(request: Request) -> Response:
    service = ArgusService()
    schedules = service.get_schedules_for_user(get_current_user())
    return render_template(request, "profile_schedules.html.j2", schedules=schedules)


attach(bp, notifications_bp)
attach(bp, teams_bp)
