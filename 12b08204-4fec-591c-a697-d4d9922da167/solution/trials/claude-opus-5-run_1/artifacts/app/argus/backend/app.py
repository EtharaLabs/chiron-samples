"""The application factory.

Reads the configuration, opens the database connection, wires the routers and
the middleware, and hands back a plain FastAPI application. Gunicorn's Uvicorn
worker, the test client and the replay service all drive the same object.

The middleware is wired outermost-first, which is the reverse of the order the
calls below add it in. From the outside in:

* the session cookie, so everything beneath it reads and writes one session;
* the request instrumentation, so the status it records is the one that is
  actually sent, including a status produced by the error boundary;
* the error boundary, which turns anything raised beneath it into a response;
* the current user, resolved for every request, routed or not, so a bad
  credential is refused whether or not the path exists;
* the routing compatibility layer, which answers ``OPTIONS``, the wrong method
  and a missing trailing slash;
* the router.
"""
import logging
import os

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from jwt import PyJWKClient
from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles

from argus.backend.controller import admin, api, auth, main
from argus.backend.db import ScyllaCluster
from argus.backend.error_handlers import build_error_response
from argus.backend.metrics import (
    DO_NOT_TRACK,
    build_instrumentator,
    generate_metrics,
    multiproc_dir,
)
from argus.backend.middleware import (
    ArgusAuthMiddleware,
    ArgusErrorMiddleware,
    RoutingCompatibilityMiddleware,
)
from argus.backend.routing import MARK_DISPATCHED, NamedASGIApp, READ_METHODS, attach
from argus.backend.service.user import api_login_required, cache_ssh_tunnel_server_allowed_endpoints
from argus.backend.session import ArgusSessionMiddleware
from argus.backend.urls import register_routes
from argus.backend.util.config import Config
from argus.backend.util.logsetup import setup_application_logging

LOGGER = logging.getLogger(__name__)

#: Where the browser asks for the application's static assets, and the
#: directory they are served from.
STATIC_URL_PATH = "/s"
STATIC_DIRECTORY = "public"


def _register_metrics_endpoint(app: FastAPI) -> None:
    """Expose ``/metrics``.

    Behind the same authentication as the API when the values are sharded
    across worker processes, as they are in any real deployment.
    """
    guards = [api_login_required()] if multiproc_dir() else []

    @app.api_route("/metrics", methods=READ_METHODS, name="prometheus_metrics",
                   dependencies=guards, include_in_schema=False)
    def prometheus_metrics(request: Request, names: list[str] = Query(default=[], alias="name[]")) -> Response:
        # The scrape itself is not measured: it would report its own latency
        # and inflate the counter it is reading.
        request.scope[DO_NOT_TRACK] = True
        body, content_type = generate_metrics(request.headers.get("Accept"), list(names) or None)
        return Response(content=body, headers={"Content-Type": content_type})


def create_app(config: dict | None = None) -> FastAPI:
    app = FastAPI(
        title="Argus",
        # No generated documentation and no schema: the application serves the
        # routes below and nothing else.
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        # Werkzeug never stripped or added a trailing slash on its own; the
        # redirects it did issue are reproduced by the compatibility layer.
        redirect_slashes=False,
        dependencies=[MARK_DISPATCHED],
    )

    Config.update(Config.load_yaml_config())
    if config:
        Config.update(config)

    if "cf" in Config.get("LOGIN_METHODS", []):
        cf_domain = Config.get("CLOUDFLARE_ACCESS_TEAM_DOMAIN")
        if cf_domain:
            Config.update({"CLOUDFLARE_ACCESS_JWK_CLIENT": PyJWKClient(
                f"https://{cf_domain}/cdn-cgi/access/certs",
                cache_keys=True,
                lifespan=3600,
                timeout=5,
            )})
        else:
            LOGGER.warning("Cloudflare Access enabled but CLOUDFLARE_ACCESS_TEAM_DOMAIN is missing")

    setup_application_logging(log_level=Config.require("APP_LOG_LEVEL"))
    LOGGER.info("Starting Scylla Cluster connection...")
    ScyllaCluster.get(Config.as_dict())

    LOGGER.info("Registering routers...")
    attach(app.router, auth.bp)
    attach(app.router, main.bp)
    attach(app.router, api.bp)
    attach(app.router, admin.bp)
    _register_metrics_endpoint(app)
    app.routes.append(Mount(
        STATIC_URL_PATH,
        app=NamedASGIApp(StaticFiles(directory=STATIC_DIRECTORY), "static"),
        name="static",
    ))

    # Exceptions are answered by one policy, wherever they are raised: these
    # two handlers cover what the router itself raises, and the error boundary
    # below covers everything else.
    app.add_exception_handler(HTTPException, build_error_response)
    app.add_exception_handler(RequestValidationError, build_error_response)

    app.add_middleware(RoutingCompatibilityMiddleware)
    app.add_middleware(ArgusAuthMiddleware)
    app.add_middleware(ArgusErrorMiddleware)
    build_instrumentator().instrument(app)
    app.add_middleware(ArgusSessionMiddleware, secret_key=Config.require("SECRET_KEY"))

    register_routes(app.routes)
    cache_ssh_tunnel_server_allowed_endpoints(app)

    LOGGER.info("Ready.")
    return app
