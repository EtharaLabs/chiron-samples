from pydantic import BaseModel, ConfigDict
from argus.backend.http import validate_json_content, validate_parameter
from fastapi import APIRouter, Request, Query, Body, Depends
from argus.backend.util.config import Config
from argus.backend.http import require_login
import logging
import logging
from uuid import UUID
from argus.backend.controller.views_widgets.highlights import bp as highlights_bp
from argus.backend.controller.views_widgets.summary import bp as summary_bp
from argus.backend.controller.views_widgets.graphs import bp as graphs_bp
from argus.backend.controller.views_widgets.nemesis_stats import bp as nemesis_stats_bp
from argus.backend.controller.views_widgets.graphed_stats import bp as graphed_stats_bp
from argus.backend.controller.views_widgets.pytest import bp as pytest_bp
from argus.backend.error_handlers import APIException, handle_api_exception
from argus.backend.models.web import User
from argus.backend.service.stats import ViewStatsCollector
from argus.backend.service.views import UserViewService
from argus.backend.http import ArgusRoute
bp = APIRouter(route_class=ArgusRoute, prefix='/views')
LOGGER = logging.getLogger(__name__)
bp.include_router(highlights_bp)
bp.include_router(summary_bp)
bp.include_router(graphs_bp)
bp.include_router(graphed_stats_bp)
bp.include_router(nemesis_stats_bp)
bp.include_router(pytest_bp)

class ViewApiException(APIException):
    pass

@bp.api_route('/', methods=['GET', 'HEAD'], name='api.view_api.index', dependencies=[Depends(require_login)], response_model=None)
def index(request: Request):
    return {'status': 'ok', 'response': {'version': 'v1'}}

class CreateViewBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    items: object
    name: object
    settings: object

@bp.api_route('/create', methods=['POST'], name='api.view_api.create_view', dependencies=[Depends(require_login)], response_model=None)
def create_view(request: Request, *, body_data: CreateViewBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    service = UserViewService()
    view = service.create_view(name=payload['name'], items=payload['items'], widget_settings=payload['settings'], description=payload.get('description'), display_name=payload.get('displayName'), request=request)
    return {'status': 'ok', 'response': view}

@bp.api_route('/get', methods=['GET', 'HEAD'], name='api.view_api.get_view', dependencies=[Depends(require_login)], response_model=None)
def get_view(request: Request, *, query_viewId: UUID | None=Query(..., alias='viewId')):
    query_viewId = str(query_viewId) if query_viewId is not None else None
    validate_parameter(query_viewId, UUID, 'query_viewId')
    view_id = query_viewId
    if not view_id:
        raise ViewApiException('No viewId provided.')
    service = UserViewService()
    view = service.get_view(UUID(view_id))
    return {'status': 'ok', 'response': view}

@bp.api_route('/all', methods=['GET', 'HEAD'], name='api.view_api.get_all_views', dependencies=[Depends(require_login)], response_model=None)
def get_all_views(request: Request, *, query_userId: UUID | None=Query(None, alias='userId')):
    query_userId = str(query_userId) if query_userId is not None else None
    validate_parameter(query_userId, UUID, 'query_userId')
    user_id = query_userId
    if user_id:
        user = User.get(id=UUID(user_id))
    else:
        user = None
    service = UserViewService()
    views = service.get_all_views(user)
    return {'status': 'ok', 'response': views}

class UpdateViewBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    updateData: object
    viewId: object

@bp.api_route('/update', methods=['POST'], name='api.view_api.update_view', dependencies=[Depends(require_login)], response_model=None)
def update_view(request: Request, *, body_data: UpdateViewBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    service = UserViewService()
    res = service.update_view(view_id=payload['viewId'], update_data=payload['updateData'], request=request)
    return {'status': 'ok', 'response': res}

class DeleteViewBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    viewId: object

@bp.api_route('/delete', methods=['POST'], name='api.view_api.delete_view', dependencies=[Depends(require_login)], response_model=None)
def delete_view(request: Request, *, body_data: DeleteViewBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    service = UserViewService()
    res = service.delete_view(payload['viewId'], request=request)
    return {'status': 'ok', 'response': res}

@bp.api_route('/search', methods=['GET', 'HEAD'], name='api.view_api.search_tests', dependencies=[Depends(require_login)], response_model=None)
def search_tests(request: Request, *, query_query: str | None=Query(None, alias='query')):
    query = query_query
    service = UserViewService()
    if query:
        res = service.test_lookup(query)
    else:
        res = []
    return {'status': 'ok', 'response': {'hits': res, 'total': len(res)}}

@bp.api_route('/stats', methods=['GET', 'HEAD'], name='api.view_api.view_stats', dependencies=[Depends(require_login)], response_model=None)
def view_stats(request: Request, *, query_viewId: str | None=Query(..., alias='viewId'), query_limited: int | None=Query(0, alias='limited'), query_productVersion: str | None=Query(None, alias='productVersion'), query_includeNoVersion: int | None=Query(True, alias='includeNoVersion'), query_imageId: str | None=Query(None, alias='imageId'), query_force: int | None=Query(0, alias='force'), query_widgetId: int | None=Query(None, alias='widgetId')):
    query_widgetId = str(query_widgetId) if query_widgetId is not None else None
    query_force = str(query_force) if query_force is not None else None
    query_includeNoVersion = str(query_includeNoVersion) if query_includeNoVersion is not None else None
    query_limited = str(query_limited) if query_limited is not None else None
    validate_parameter(query_limited, int, 'query_limited')
    validate_parameter(query_includeNoVersion, int, 'query_includeNoVersion')
    validate_parameter(query_force, int, 'query_force')
    validate_parameter(query_widgetId, int, 'query_widgetId')
    view_id = query_viewId
    if not view_id:
        raise ViewApiException('No view id provided.')
    limited = bool(int(query_limited))
    version = query_productVersion
    include_no_version = bool(int(query_includeNoVersion))
    image_id = query_imageId
    force = bool(int(query_force))
    widget_id = query_widgetId
    if widget_id:
        widget_id = int(widget_id)
    collector = ViewStatsCollector(view_id=view_id, filter=version)
    stats = collector.collect(limited=limited, force=force, include_no_version=include_no_version, widget_id=widget_id, image_id=image_id, request=request)
    res = {'status': 'ok', 'response': stats}
    return res

@bp.api_route('/{view_id}/versions', methods=['GET', 'HEAD'], name='api.view_api.view_versions', dependencies=[Depends(require_login)], response_model=None)
def view_versions(request: Request, view_id: str):
    service = UserViewService()
    res = service.get_versions_for_view(view_id)
    return {'status': 'ok', 'response': res}

@bp.api_route('/{view_id}/images', methods=['GET', 'HEAD'], name='api.view_api.view_images', dependencies=[Depends(require_login)], response_model=None)
def view_images(request: Request, view_id: str):
    service = UserViewService()
    res = service.get_images_for_view(view_id)
    return {'status': 'ok', 'response': res}

@bp.api_route('/{view_id}/resolve', methods=['GET', 'HEAD'], name='api.view_api.view_resolve', dependencies=[Depends(require_login)], response_model=None)
def view_resolve(request: Request, view_id: str):
    service = UserViewService()
    res = service.resolve_view_for_edit(view_id)
    return {'status': 'ok', 'response': res}

@bp.api_route('/{view_id}/resolve/tests', methods=['GET', 'HEAD'], name='api.view_api.view_resolve_tests', dependencies=[Depends(require_login)], response_model=None)
def view_resolve_tests(request: Request, view_id: str):
    service = UserViewService()
    res = service.resolve_view_tests(view_id)
    return {'status': 'ok', 'response': res}

@bp.api_route('/{view_id}/pytest/results', methods=['GET', 'HEAD'], name='api.view_api.view_get_pytest_results', dependencies=[Depends(require_login)], response_model=None)
def view_get_pytest_results(request: Request, view_id: str):
    service = UserViewService()
    res = service.get_pytest_view_results(view_id)
    return {'status': 'ok', 'response': res}
bp.routes.sort(key=lambda r: ('{path:path}' in getattr(r, 'path', ''), sum((1 for c in getattr(r, 'path', '') if c == '{')), -len(getattr(r, 'path', ''))))
