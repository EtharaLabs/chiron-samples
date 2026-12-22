import os
import hashlib

from fastapi import APIRouter, Form, Request
from starlette.responses import Response
from werkzeug.security import check_password_hash
from coodie.exceptions import DocumentNotFound

from argus.backend.context import get_current_user
from argus.backend.error_handlers import abort
from argus.backend.models.web import User, UserRoles
from argus.backend.responses import redirect
from argus.backend.routing import READ_METHODS
from argus.backend.service.user import (
    UserService,
    UserServiceException,
    check_roles,
    login_required,
)
from argus.backend.session import flash
from argus.backend.templating import render_template
from argus.backend.urls import url_path_for
from argus.backend.util.config import Config

bp = APIRouter(prefix="/auth")


@bp.api_route("/register", methods=[*READ_METHODS, "POST"], name="auth.register")
def register() -> Response:
    return redirect(url_path_for("auth.login"))


def _new_csrf_token() -> str:
    return hashlib.sha256((os.urandom(64))).hexdigest()


def _login_page(request: Request, token: str) -> Response:
    return render_template(
        request, 'auth/login.html.j2',
        csrf_token=token,
        github_cid=Config.get("GITHUB_CLIENT_ID", "NO_CLIENT_ID"),
        github_scopes=Config.get("GITHUB_SCOPES", "user:email read:user read:org"),
    )


@bp.api_route("/login", methods=READ_METHODS, name="auth.login")
def login(request: Request) -> Response:
    if already_signed_in := _redirect_if_signed_in(request):
        return already_signed_in

    token = _new_csrf_token()
    request.session["csrf_token"] = token
    return _login_page(request, token)


@bp.post("/login", name="auth.login")
def login_submit(
    request: Request,
    username: str | None = Form(None),
    password: str | None = Form(None),
) -> Response:
    if already_signed_in := _redirect_if_signed_in(request):
        return already_signed_in

    token = _new_csrf_token()
    request.session["csrf_token"] = token

    try:
        if "password" not in Config.get("LOGIN_METHODS", []):
            raise UserServiceException("Password Login is disabled")
        if username is None or password is None:
            raise abort(400)

        try:
            user: User = User.get(username=username)
        except DocumentNotFound:
            raise UserServiceException("User not found")

        if not check_password_hash(user.password, password):
            raise UserServiceException("Incorrect Password")

        request.session.clear()
        request.session["user_id"] = str(user.id)
        request.session["csrf_token"] = token
    except UserServiceException as exc:
        flash(request, next(iter(exc.args), "No message"), category="error")

    return redirect(url_path_for('main.home'))


def _redirect_if_signed_in(request: Request) -> Response | None:
    if get_current_user():
        if redirect_target := request.session.pop("redirect_target", None):
            return redirect(redirect_target)
        return redirect(url_path_for("main.home"))
    return None


@bp.post("/login/cf", name="auth.cf_login")
def cf_login(request: Request) -> Response:
    res = UserService().cf_login_or_register(request)
    if not res["redirect_optional"]:
        return redirect(url_path_for(res["redirect_to"]))
    if redirect_target := request.session.pop("redirect_target", None):
        return redirect(redirect_target)
    return redirect(url_path_for(res["redirect_to"]))


@bp.post("/profile/api/token/generate", name="auth.generate_api_token",
         dependencies=[login_required()])
def generate_api_token(request: Request) -> Response:
    new_token = UserService().generate_token(get_current_user())
    request.session["token_generated"] = new_token
    return redirect(url_path_for('main.profile'))


@bp.api_route("/admin/impersonate", methods=READ_METHODS, name="auth.switch_user",
              dependencies=[check_roles(UserRoles.Admin), login_required()])
def switch_user(request: Request) -> Response:
    users = UserService().get_users_privileged(service_only=True)
    return render_template(request, 'auth/user_switch.html.j2', users=users)


@bp.post("/admin/impersonate", name="auth.switch_user",
         dependencies=[check_roles(UserRoles.Admin), login_required()])
def switch_user_submit(request: Request, user_id: str | None = Form(None)) -> Response:
    if user_id is None:
        flash(request, "No user id", category="error")
        return redirect(url_path_for('main.profile'))
    UserService().set_user_impersonation(user_id, request.session)
    return redirect(url_path_for('main.profile'))


@bp.post("/admin/impersonate/stop", name="auth.stop_impersonation",
         dependencies=[login_required()])
def stop_impersonation(request: Request) -> Response:
    UserService().stop_user_impersonation(request.session)
    return redirect(url_path_for('main.profile'))


@bp.post("/logout", name="auth.logout")
def logout(request: Request) -> Response:
    request.session.clear()
    request.session["manual_logout"] = True
    return redirect(url_path_for('auth.login'))
