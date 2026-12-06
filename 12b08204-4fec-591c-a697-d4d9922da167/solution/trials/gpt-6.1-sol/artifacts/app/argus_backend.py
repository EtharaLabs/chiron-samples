import logging
from fastapi import FastAPI, Depends, Request
from fastapi.exceptions import RequestValidationError
from starlette.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from itsdangerous import URLSafeTimedSerializer, BadSignature
from jwt import PyJWKClient
from argus.backend.http import JSONResponse, EarlyResponse, authenticate, json_codec, templates
from argus.backend.util.config import Config
from argus.backend.db import ScyllaCluster
from argus.backend.template_filters import export_filters


class RequestDataMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        request.state.body = await request.body()
        request.state.form = await request.form() if request.headers.get('content-type', '').startswith(('application/x-www-form-urlencoded', 'multipart/form-data')) else {}
        request.state.json = None
        if 'application/json' in request.headers.get('content-type', '') or '+json' in request.headers.get('content-type', ''):
            try:
                request.state.json = json_codec.loads(request.state.body)
            except ValueError:
                pass
        config = request.app.state.config
        signer = URLSafeTimedSerializer(config.get('SECRET_KEY', ''), salt='cookie-session',
                                        signer_kwargs={'key_derivation': 'hmac', 'digest_method': __import__('hashlib').sha1})
        try:
            session = signer.loads(request.cookies.get('session', ''), max_age=2678400)
        except BadSignature:
            session = {}
        original = json_codec.dumps(session, sort_keys=True)
        request.scope['session'] = session
        from argus.backend.http import walk_routes, redirect_response
        import re
        paths = [(r, p) for r, p in walk_routes(request.app)]

        def matching(path):
            return [r for r, p in paths if hasattr(r, 'path_regex') and re.match('^'+re.escape(p)+r.path_regex.pattern.lstrip('^'), path)]
        if not request.url.path.endswith('/') and not matching(request.url.path) and matching(request.url.path+'/'):
            response = redirect_response(str(request.url.replace(path=request.url.path+'/')), 308)
        elif request.method == 'OPTIONS' and matching(request.url.path):
            request.scope['route'] = matching(request.url.path)[0]
            from starlette.responses import HTMLResponse
            response = HTMLResponse('')
        else:
            response = await call_next(request)
        if request.url.path.startswith('/s/') and not request.scope.get('route'):
            request.scope['route'] = next((r for r,p in paths if getattr(r,'name',None)=='static'),None)
        if json_codec.dumps(session, sort_keys=True) != original:
            if session:
                response.set_cookie('session', signer.dumps(session), httponly=True, path='/',
                                    secure=config.get('SESSION_COOKIE_SECURE', False), samesite=config.get('SESSION_COOKIE_SAMESITE'))
            else:
                response.delete_cookie('session', path='/', httponly=True, secure=config.get('SESSION_COOKIE_SECURE', False),
                                       samesite=config.get('SESSION_COOKIE_SAMESITE'))
        return response


def create_app(config=None):
    settings = Config.load_yaml_config().copy()
    if config:
        settings.update(config)
    Config.CONFIG = settings
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, default_response_class=JSONResponse,
                  dependencies=[Depends(authenticate)], redirect_slashes=False)
    app.state.config = settings
    if 'cf' in settings.get('LOGIN_METHODS', []) and settings.get('CLOUDFLARE_ACCESS_TEAM_DOMAIN'):
        settings.setdefault('CLOUDFLARE_ACCESS_JWK_CLIENT', PyJWKClient(
            f"https://{settings['CLOUDFLARE_ACCESS_TEAM_DOMAIN']}/cdn-cgi/access/certs", cache_keys=True, lifespan=3600, timeout=5))
    ScyllaCluster.get(settings)
    from argus.backend.controller import auth, main, api, admin
    for router in [auth.bp, main.bp, api.bp, admin.bp]:
        app.include_router(router)
    app.mount('/s', StaticFiles(directory='public'), name='static')
    for f in export_filters():
        templates.env.filters[f.filter_name] = f
    templates.env.policies['json.dumps_kwargs']['default'] = json_codec.default
    @app.exception_handler(EarlyResponse)
    async def early(request, exc): return exc.response

    @app.exception_handler(Exception)
    async def error(request, exc):
        from argus.backend.error_handlers import handle_api_exception, handle_profile_exception, handle_view_not_found
        from argus.backend.service.user import UserServiceException
        from argus.backend.service.views import UserViewException
        from starlette.responses import HTMLResponse
        if request.url.path.startswith(('/api/', '/admin/api/')) or isinstance(exc, RequestValidationError):
            data, status = handle_api_exception(exc, request=request)
            return JSONResponse(data, status)
        import cassandra.cluster
        if isinstance(exc, (cassandra.cluster.NoHostAvailable, cassandra.cluster.NoConnectionsAvailable)):
            from argus.backend.error_handlers import DBErrorHandler
            return JSONResponse(DBErrorHandler.handle_db_errors(exc, request=request))
        if isinstance(exc, UserServiceException):
            return handle_profile_exception(exc, request=request)
        if isinstance(exc, UserViewException):
            return handle_view_not_found(exc, request=request)
        request.state.unhandled_exception = True
        logging.exception('Request failed')
        return HTMLResponse('<!doctype html>\n<html lang=en>\n<title>500 Internal Server Error</title>\n<h1>Internal Server Error</h1>\n<p>The server encountered an internal error and was unable to complete your request. Either the server is overloaded or there is an error in the application.</p>\n', 500)
    app.add_exception_handler(RequestValidationError, error)

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        from starlette.responses import HTMLResponse
        from http import HTTPStatus
        status = HTTPStatus(exc.status_code)
        descriptions = {404: "The requested URL was not found on the server. If you entered the URL manually please check your spelling and try again.",
                        405: "The method is not allowed for the requested URL.", 400: "The browser (or proxy) sent a request that this server could not understand."}
        return HTMLResponse(f'<!doctype html>\n<html lang=en>\n<title>{exc.status_code} {status.phrase}</title>\n<h1>{status.phrase}</h1>\n<p>{descriptions.get(exc.status_code, exc.detail)}</p>\n', exc.status_code)

    app.add_middleware(RequestDataMiddleware)
    from argus.backend.metrics import instrument
    instrument(app)
    return app


start_server = create_app
