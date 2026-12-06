from argus.backend.http import required_form_value
from pydantic import BaseModel, ConfigDict
from fastapi import APIRouter, Request, Form, Depends
from argus.backend.util.config import Config
from argus.backend.http import render_template, flash, url_for, redirect_response, require_login, require_roles
import logging
import os
import hashlib
from werkzeug.security import check_password_hash
from coodie.exceptions import DocumentNotFound
from argus.backend.error_handlers import handle_profile_exception
from argus.backend.models.web import User, UserRoles
from argus.backend.service.user import UserService, UserServiceException, load_logged_in_user
from argus.backend.http import ArgusRoute
bp = APIRouter(route_class=ArgusRoute, prefix='/auth')

@bp.api_route('/register', methods=('GET', 'POST', 'HEAD'), name='auth.register', dependencies=[], response_model=None)
def register(request: Request):
    return redirect_response(url_for(request, 'auth.login'))

@bp.api_route('/login', methods=('GET', 'POST', 'HEAD'), name='auth.login', dependencies=[], response_model=None)
def login(request: Request, *, form_username: str | None=Form(None, alias='username'), form_password: str | None=Form(None, alias='password')):
    if request.state.user:
        if (redirect_target := request.session.pop('redirect_target', None)):
            return redirect_response(redirect_target)
        return redirect_response(url_for(request, 'main.home'))
    token = hashlib.sha256(os.urandom(64)).hexdigest()
    request.session['csrf_token'] = token
    if request.method == 'POST':
        try:
            if 'password' not in Config.load_yaml_config().get('LOGIN_METHODS', []):
                raise UserServiceException('Password Login is disabled')
            username = required_form_value(request, 'username')
            password = required_form_value(request, 'password')
            try:
                user: User = User.get(username=username)
            except DocumentNotFound:
                raise UserServiceException('User not found')
            if not check_password_hash(user.password, password):
                raise UserServiceException('Incorrect Password')
            request.session.clear()
            request.session['user_id'] = str(user.id)
            request.session['csrf_token'] = token
        except UserServiceException as exc:
            flash(request, next(iter(exc.args), 'No message'), category='error')
        return redirect_response(url_for(request, 'main.home'))
    return render_template(request, 'auth/login.html.j2', csrf_token=token, github_cid=Config.load_yaml_config().get('GITHUB_CLIENT_ID', 'NO_CLIENT_ID'), github_scopes=Config.load_yaml_config().get('GITHUB_SCOPES', 'user:email read:user read:org'))

@bp.api_route('/login/cf', methods=('POST',), name='auth.cf_login', dependencies=[], response_model=None)
def cf_login(request: Request):
    res = UserService().cf_login_or_register(request=request)
    if not res['redirect_optional']:
        return redirect_response(url_for(request, res['redirect_to']))
    if (redirect_target := request.session.pop('redirect_target', None)):
        return redirect_response(redirect_target)
    return redirect_response(url_for(request, res['redirect_to']))

@bp.api_route('/profile/api/token/generate', methods=('POST',), name='auth.generate_api_token', dependencies=[Depends(require_login)], response_model=None)
def generate_api_token(request: Request):
    new_token = UserService().generate_token(request.state.user)
    request.session['token_generated'] = new_token
    return redirect_response(url_for(request, 'main.profile'))

@bp.api_route('/admin/impersonate', methods=('POST', 'GET', 'HEAD'), name='auth.switch_user', dependencies=[Depends(require_roles(UserRoles.Admin, api=False)), Depends(require_login)], response_model=None)
def switch_user(request: Request, *, form_user_id: str | None=Form(None, alias='user_id')):
    if request.method == 'POST':
        try:
            user_id = request.state.form['user_id']
        except KeyError:
            flash(request, 'No user id', category='error')
            return redirect_response(url_for(request, 'main.profile'))
        UserService().set_user_impersonation(user_id, request=request)
        return redirect_response(url_for(request, 'main.profile'))
    users = UserService().get_users_privileged(service_only=True)
    return render_template(request, 'auth/user_switch.html.j2', users=users)

@bp.api_route('/admin/impersonate/stop', methods=('POST',), name='auth.stop_impersonation', dependencies=[Depends(require_login)], response_model=None)
def stop_impersonation(request: Request):
    UserService().stop_user_impersonation(request=request)
    return redirect_response(url_for(request, 'main.profile'))

@bp.api_route('/logout', methods=('POST',), name='auth.logout', dependencies=[], response_model=None)
def logout(request: Request):
    request.session.clear()
    request.session['manual_logout'] = True
    return redirect_response(url_for(request, 'auth.login'))
bp.routes.sort(key=lambda r: ('{path:path}' in getattr(r, 'path', ''), sum((1 for c in getattr(r, 'path', '') if c == '{')), -len(getattr(r, 'path', ''))))
