import logging
from uuid import UUID

from fastapi import APIRouter, Body, Query
from starlette.responses import Response

from argus.backend.controller.views_widgets.highlights import bp as highlights_bp
from argus.backend.controller.views_widgets.summary import bp as summary_bp
from argus.backend.controller.views_widgets.graphs import bp as graphs_bp
from argus.backend.controller.views_widgets.nemesis_stats import bp as nemesis_stats_bp
from argus.backend.controller.views_widgets.graphed_stats import bp as graphed_stats_bp
from argus.backend.controller.views_widgets.pytest import bp as pytest_bp
from argus.backend.error_handlers import APIException
from argus.backend.models.web import User
from argus.backend.routing import READ_METHODS, attach
from argus.backend.service.stats import ViewStatsCollector
from argus.backend.service.user import api_login_required
from argus.backend.service.views import UserViewService
from argus.backend.util.encoders import ArgusJSONResponse

bp = APIRouter(prefix="/views")
LOGGER = logging.getLogger(__name__)


class ViewApiException(APIException):
    pass


# The widget routers answer under /views/widgets/..., so they are mounted
# before the /views/<view_id>/... routes that would otherwise claim those paths.
attach(bp, highlights_bp)
attach(bp, summary_bp)
attach(bp, graphs_bp)
attach(bp, graphed_stats_bp)
attach(bp, nemesis_stats_bp)
attach(bp, pytest_bp)


@bp.api_route("/", methods=READ_METHODS, name="api.view_api.index",
              dependencies=[api_login_required()])
def index() -> Response:
    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "version": "v1",
        }
    })


@bp.post("/create", name="api.view_api.create_view", dependencies=[api_login_required()])
def create_view(payload: dict = Body(...)) -> Response:
    service = UserViewService()
    view = service.create_view(
        name=payload["name"],
        items=payload["items"],
        widget_settings=payload["settings"],
        description=payload.get("description"),
        display_name=payload.get("displayName")
    )
    return ArgusJSONResponse({
        "status": "ok",
        "response": view
    })


@bp.api_route("/get", methods=READ_METHODS, name="api.view_api.get_view",
              dependencies=[api_login_required()])
def get_view(viewId: str = Query("")) -> Response:
    if not viewId:
        raise ViewApiException("No viewId provided.")
    service = UserViewService()
    view = service.get_view(UUID(viewId))
    return ArgusJSONResponse({
        "status": "ok",
        "response": view
    })


@bp.api_route("/all", methods=READ_METHODS, name="api.view_api.get_all_views",
              dependencies=[api_login_required()])
def get_all_views(userId: str | None = Query(None)) -> Response:
    user = User.get(id=UUID(userId)) if userId else None
    service = UserViewService()
    views = service.get_all_views(user)
    return ArgusJSONResponse({
        "status": "ok",
        "response": views
    })


@bp.post("/update", name="api.view_api.update_view", dependencies=[api_login_required()])
def update_view(payload: dict = Body(...)) -> Response:
    service = UserViewService()
    res = service.update_view(view_id=payload["viewId"], update_data=payload["updateData"])
    return ArgusJSONResponse({
        "status": "ok",
        "response": res
    })


@bp.post("/delete", name="api.view_api.delete_view", dependencies=[api_login_required()])
def delete_view(payload: dict = Body(...)) -> Response:
    service = UserViewService()
    res = service.delete_view(payload["viewId"])
    return ArgusJSONResponse({
        "status": "ok",
        "response": res
    })


@bp.api_route("/search", methods=READ_METHODS, name="api.view_api.search_tests",
              dependencies=[api_login_required()])
def search_tests(query: str | None = Query(None)) -> Response:
    service = UserViewService()
    res = service.test_lookup(query) if query else []
    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "hits": res,
            "total": len(res)
        }
    })


@bp.api_route("/stats", methods=READ_METHODS, name="api.view_api.view_stats",
              dependencies=[api_login_required()])
def view_stats(
    viewId: str = Query(""),
    limited: int = Query(0),
    productVersion: str | None = Query(None),
    includeNoVersion: int = Query(1),
    imageId: str | None = Query(None),
    force: int = Query(0),
    widgetId: int | None = Query(None),
) -> Response:
    if not viewId:
        raise ViewApiException("No view id provided.")
    collector = ViewStatsCollector(view_id=viewId, filter=productVersion)
    stats = collector.collect(limited=bool(limited), force=bool(force),
                              include_no_version=bool(includeNoVersion),
                              widget_id=widgetId, image_id=imageId)

    return ArgusJSONResponse({
        "status": "ok",
        "response": stats
    })


@bp.api_route("/{view_id}/versions", methods=READ_METHODS, name="api.view_api.view_versions",
              dependencies=[api_login_required()])
def view_versions(view_id: str) -> Response:
    service = UserViewService()
    res = service.get_versions_for_view(view_id)
    return ArgusJSONResponse({
        "status": "ok",
        "response": res
    })


@bp.api_route("/{view_id}/images", methods=READ_METHODS, name="api.view_api.view_images",
              dependencies=[api_login_required()])
def view_images(view_id: str) -> Response:
    service = UserViewService()
    res = service.get_images_for_view(view_id)
    return ArgusJSONResponse({
        "status": "ok",
        "response": res
    })


@bp.api_route("/{view_id}/resolve", methods=READ_METHODS, name="api.view_api.view_resolve",
              dependencies=[api_login_required()])
def view_resolve(view_id: str) -> Response:
    service = UserViewService()
    res = service.resolve_view_for_edit(view_id)
    return ArgusJSONResponse({
        "status": "ok",
        "response": res
    })


@bp.api_route("/{view_id}/resolve/tests", methods=READ_METHODS,
              name="api.view_api.view_resolve_tests", dependencies=[api_login_required()])
def view_resolve_tests(view_id: str) -> Response:
    service = UserViewService()
    res = service.resolve_view_tests(view_id)
    return ArgusJSONResponse({
        "status": "ok",
        "response": res
    })


@bp.api_route("/{view_id}/pytest/results", methods=READ_METHODS,
              name="api.view_api.view_get_pytest_results", dependencies=[api_login_required()])
def view_get_pytest_results(view_id: str) -> Response:
    service = UserViewService()
    res = service.get_pytest_view_results(view_id)
    return ArgusJSONResponse({
        "status": "ok",
        "response": res
    })
