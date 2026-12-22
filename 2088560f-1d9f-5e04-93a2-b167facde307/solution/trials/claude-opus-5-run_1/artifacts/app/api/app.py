import json

from fastapi import FastAPI, Request
from starlette.responses import HTMLResponse, Response

from api.config import Config, settings
from api.db import db
from api.errors import register_error_handlers
from api.middleware import CORSMiddleware, OptionsMiddleware, route_table
from api.openapi import apispec, docs_page
from api.responses import APIJSONResponse

DOCS_PATH = '/docs'
APISPEC_PATH = '/apispec.json'

REDIRECT_BODY = (
    '<!doctype html>\n'
    '<html lang=en>\n'
    '<title>Redirecting...</title>\n'
    '<h1>Redirecting...</h1>\n'
    '<p>You should be redirected automatically to the target URL: '
    f'<a href="{DOCS_PATH}">{DOCS_PATH}</a>. If not, click the link.\n'
)


def create_app(config_class=Config):
    settings.use(config_class)
    db.init()

    import api  # noqa: F401
    from api import models  # noqa: F401

    app = FastAPI(
        title=settings.APIFAIRY_TITLE,
        version=settings.APIFAIRY_VERSION,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        default_response_class=APIJSONResponse,
    )
    # an unknown URL is an error, it is not redirected to a similar one
    app.router.redirect_slashes = False

    register_error_handlers(app)

    # routers
    from api.tokens import tokens
    from api.users import users
    from api.posts import posts
    routers = [('/api', tokens), ('/api', users), ('/api', posts)]
    for prefix, router in routers:
        app.include_router(router, prefix=prefix)

    @app.api_route('/', methods=['GET', 'HEAD'], include_in_schema=False)
    def index():  # pragma: no cover
        return Response(content=REDIRECT_BODY, status_code=302,
                        headers={'Location': DOCS_PATH},
                        media_type='text/html; charset=utf-8')

    @app.api_route(DOCS_PATH, methods=['GET', 'HEAD'], include_in_schema=False)
    def docs():
        title = f'{settings.APIFAIRY_TITLE} {settings.APIFAIRY_VERSION}'
        return HTMLResponse(docs_page(title, APISPEC_PATH))

    @app.api_route(APISPEC_PATH, methods=['GET', 'HEAD'],
                   include_in_schema=False)
    def apispec_json(request: Request):
        spec = apispec(str(request.base_url), (api.__doc__ or '').strip())
        return Response(content=json.dumps(spec),
                        media_type='application/json')

    # middleware, from the innermost to the outermost
    app.add_middleware(OptionsMiddleware, routes=route_table(app, routers))
    if settings.USE_CORS:  # pragma: no branch
        app.add_middleware(CORSMiddleware)

    return app
