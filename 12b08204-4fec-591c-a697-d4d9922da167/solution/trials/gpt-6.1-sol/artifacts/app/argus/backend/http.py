"""Shared native ASGI responses, authentication dependencies and template context."""
import json
import logging
from html import escape
from urllib.parse import urlencode
from fastapi import Request
from starlette.responses import Response, HTMLResponse
from starlette.templating import Jinja2Templates
from itsdangerous import URLSafeTimedSerializer
from argus.backend.util.encoders import ArgusJSONEncoder, ArgusJSONProvider
from argus.backend.util.config import Config


class JSONCodec:
    default = staticmethod(ArgusJSONProvider.default)

    @staticmethod
    def dumps(value, **kwargs):
        return json.dumps(value, default=ArgusJSONProvider.default, **kwargs)
    loads = staticmethod(json.loads)


json_codec = JSONCodec()


class JSONResponse(Response):
    media_type = 'application/json'

    def render(self, content):
        return (json_codec.dumps(content, separators=(',', ':')) + '\n').encode()


def flash(request: Request, message, category='message'):
    request.session.setdefault('_flashes', []).append((category, message))


def walk_routes(router, prefix=''):
    for route in router.routes:
        if hasattr(route, 'original_router'):
            yield from walk_routes(route.original_router, prefix + route.include_context.prefix)
        else:
            yield (route, prefix)


_url_priority = {}


def url_for(request: Request, endpoint, _external=False, **values):
    candidates = [(r, p) for r, p in walk_routes(request.app) if getattr(r, 'name', None) == endpoint]
    candidates.sort(key=lambda item: _url_priority.get((endpoint, item[0].path), 0))
    for r, prefix in candidates:
        params = r.param_convertors
        if endpoint == 'static' and 'filename' in values:
            values['path'] = values.pop('filename')
        if set(params).issubset(values):
            path = prefix + str(r.url_path_for(endpoint, **{k: str(values[k]) for k in params}))
            query = {k: v for k, v in values.items() if k not in params}
            if query:
                path += '?' + urlencode(query, doseq=True)
            return str(request.base_url).rstrip('/') + path if _external else path
    raise RuntimeError(f'Unknown URL {endpoint}')


def redirect_response(location, code=302):
    body = '<!doctype html>\n<html lang=en>\n<title>Redirecting...</title>\n<h1>Redirecting...</h1>\n<p>You should be redirected automatically to the target URL: <a href="' + \
        escape(str(location), quote=True) + '">' + escape(str(location)) + '</a>. If not, click the link.\n'
    return HTMLResponse(body, status_code=code, headers={'location': str(location)})


def template_context(request):
    def flashed(with_categories=False, category_filter=()):
        if not hasattr(request.state,'flashed_messages'):
            request.state.flashed_messages=request.session.pop('_flashes',[])
        return [item if with_categories else item[1] for item in request.state.flashed_messages if not category_filter or item[0] in category_filter]
    return dict(g={'user':getattr(request.state,'user',None)},current_user=getattr(request.state,'user',None),session=request.session,config=Config.load_yaml_config(),url_for=lambda endpoint,**kw:url_for(request,endpoint,**kw),get_flashed_messages=flashed)

templates = Jinja2Templates(directory='templates', context_processors=[template_context])


def render_template(request, template, **context):
    if request is None:
        return templates.env.get_template(template).render(**context)
    return templates.TemplateResponse(request, template, context)


class EarlyResponse(Exception):

    def __init__(self, response):
        self.response = response


async def authenticate(request: Request):
    from argus.backend.service.user import load_logged_in_user
    request.state.user = None
    load_logged_in_user(request=request)


async def require_login(request: Request):
    from argus.backend.service.user import is_scoped_ssh_tunnel_server_blocked
    api = request.url.path.startswith(('/api/', '/admin/api/')) or request.url.path == '/metrics'
    user = request.state.user
    if user is None:
        if api:
            raise EarlyResponse(JSONResponse({'status': 'error', 'message': 'Authorization required'}, 403))
        flash(request, 'Unauthorized, please login', 'error')
        request.session['redirect_target'] = request.url.path + '?' + request.url.query
        raise EarlyResponse(redirect_response(url_for(request, 'auth.login')))
    if is_scoped_ssh_tunnel_server_blocked(user, request=request):
        if api:
            raise EarlyResponse(JSONResponse({'status': 'error', 'message': 'Authorization required'}, 403))
        flash(request, 'Not authorized to access this area', 'error')
        raise EarlyResponse(redirect_response(url_for(request, 'main.home')))


def require_roles(roles, api=False):

    async def dependency(request: Request):
        from argus.backend.service.user import UserService
        if not UserService.check_roles(roles, request.state.user):
            if api:
                raise EarlyResponse(JSONResponse({'status': 'error', 'message': 'Forbidden'}, 403))
            flash(request, 'Not authorized to access this area', 'error')
            raise EarlyResponse(redirect_response(url_for(request, 'main.home')))
    return dependency


import functools
import inspect
from fastapi.routing import APIRoute


class ArgusRoute(APIRoute):

    def get_route_handler(self):
        handler = super().get_route_handler()

        async def dispatch(request):
            try:
                return await handler(request)
            except EarlyResponse as exc:
                return exc.response
            except Exception as exc:
                error_handler = next((request.app.exception_handlers[c] for c in type(exc).__mro__ if c in request.app.exception_handlers),None)
                if error_handler:
                    return await error_handler(request, exc)
                raise
        return dispatch

    def __init__(self, path, endpoint, **kwargs):
        if not getattr(endpoint, '_argus_response', False):
            original = endpoint

            @functools.wraps(original)
            async def endpoint(*args, **kw):
                from starlette.concurrency import run_in_threadpool
                result = await original(*args, **kw) if inspect.iscoroutinefunction(original) else await run_in_threadpool(original, *args, **kw)
                if isinstance(result, Response):
                    return result
                if isinstance(result, (dict, list)):
                    return JSONResponse(result)
                if result is None:
                    raise TypeError('The view function did not return a valid response.')
                return HTMLResponse(result)
            endpoint._argus_response = True
        key = (kwargs.get('name'), path)
        _url_priority.setdefault(key, len(_url_priority))
        super().__init__(path, endpoint, **kwargs)


def validate_json_content(request):
    from fastapi.exceptions import RequestValidationError
    content_type = request.headers.get('content-type', '').split(';', 1)[0]
    if content_type != 'application/json' and (not content_type.endswith('+json')):
        raise RequestValidationError([{'loc': ('body',), 'msg': 'Expected JSON content type', 'type': 'json_type'}])


def validate_parameter(value, parser, name):
    from fastapi.exceptions import RequestValidationError
    if value is None:
        return
    try:
        parser(value)
    except (ValueError, TypeError, AttributeError) as exc:
        raise RequestValidationError([{'loc': ('query', name), 'msg': str(exc), 'type': 'value_error'}]) from exc


def render_template_text(request, template, **context):
    return templates.env.get_template(template).render(request=request, **template_context(request), **context)

def required_form_value(request,key):
    from starlette.exceptions import HTTPException
    try:return request.state.form[key]
    except KeyError as exc:raise HTTPException(400) from exc
