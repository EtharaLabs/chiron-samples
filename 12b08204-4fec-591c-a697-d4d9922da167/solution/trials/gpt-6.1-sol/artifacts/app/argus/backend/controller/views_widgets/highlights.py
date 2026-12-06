from pydantic import BaseModel, ConfigDict
from argus.backend.http import validate_json_content, validate_parameter
from fastapi import APIRouter, Request, Query, Body, Depends
from argus.backend.util.config import Config
from argus.backend.http import require_login
import logging
from dataclasses import asdict
from uuid import UUID
from argus.backend.service.views_widgets.highlights import HighlightCreate, HighlightsService, HighlightArchive, HighlightUpdate, HighlightSetAssignee, HighlightSetCompleted, CommentUpdate, CommentDelete, CommentCreate, HighlightGroupCreate
from argus.backend.http import ArgusRoute
bp = APIRouter(route_class=ArgusRoute, prefix='/widgets')

@bp.api_route('/highlights/create', methods=['POST'], name='api.view_api.view_widgets.create_highlight', dependencies=[Depends(require_login)], response_model=None)
def create_highlight(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    creator_id = request.state.user.id
    payload = HighlightCreate(**body_data)
    service = HighlightsService()
    highlight = service.create(creator_id, payload, request=request)
    return {'status': 'ok', 'response': asdict(highlight)}

@bp.api_route('/highlights/create_group', methods=['POST'], name='api.view_api.view_widgets.create_highlight_group', dependencies=[Depends(require_login)], response_model=None)
def create_highlight_group(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    creator_id = request.state.user.id
    payload = HighlightGroupCreate(**body_data)
    service = HighlightsService()
    action_items = service.create_group(creator_id, payload, request=request)
    return {'status': 'ok', 'response': [asdict(action) for action in action_items]}

@bp.api_route('/highlights', methods=['GET', 'HEAD'], name='api.view_api.view_widgets.get_highlights', dependencies=[Depends(require_login)], response_model=None)
def get_highlights(request: Request, *, query_view_id: UUID | None=Query(None, alias='view_id'), query_index: int | None=Query(None, alias='index')):
    query_index = str(query_index) if query_index is not None else None
    query_view_id = str(query_view_id) if query_view_id is not None else None
    validate_parameter(query_view_id, UUID, 'query_view_id')
    validate_parameter(query_index, int, 'query_index')
    view_id = UUID(query_view_id)
    index = int(query_index)
    service = HighlightsService()
    highlights, action_items = service.get_highlights(view_id, index)
    return {'status': 'ok', 'response': {'highlights': [asdict(h) for h in highlights], 'action_items': [asdict(a) for a in action_items]}}

@bp.api_route('/highlights/archive', methods=['POST'], name='api.view_api.view_widgets.archive_highlight', dependencies=[Depends(require_login)], response_model=None)
def archive_highlight(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = HighlightArchive(**body_data)
    service = HighlightsService()
    service.archive_highlight(payload, request=request)
    return {'status': 'ok'}

@bp.api_route('/highlights/unarchive', methods=['POST'], name='api.view_api.view_widgets.unarchive_highlight', dependencies=[Depends(require_login)], response_model=None)
def unarchive_highlight(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = HighlightArchive(**body_data)
    service = HighlightsService()
    service.unarchive_highlight(payload, request=request)
    return {'status': 'ok'}

@bp.api_route('/highlights/update', methods=['POST'], name='api.view_api.view_widgets.update_highlight', dependencies=[Depends(require_login)], response_model=None)
def update_highlight(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = HighlightUpdate(**body_data)
    service = HighlightsService()
    updated_highlight = service.update_highlight(request.state.user.id, payload, request=request)
    return {'status': 'ok', 'response': asdict(updated_highlight)}

@bp.api_route('/highlights/set_assignee', methods=['POST'], name='api.view_api.view_widgets.set_assignee', dependencies=[Depends(require_login)], response_model=None)
def set_assignee(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = HighlightSetAssignee(**body_data)
    service = HighlightsService()
    updated_action_item = service.set_assignee(payload, request=request)
    if payload.assignee_id:
        service.send_action_notification(sender_id=request.state.user.id, username=request.state.user.username, view_id=payload.view_id, assignee_id=payload.assignee_id, action=updated_action_item.content, request=request)
    return {'status': 'ok', 'response': asdict(updated_action_item)}

@bp.api_route('/highlights/set_completed', methods=['POST'], name='api.view_api.view_widgets.set_completed', dependencies=[Depends(require_login)], response_model=None)
def set_completed(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    payload = HighlightSetCompleted(**body_data)
    service = HighlightsService()
    updated_action_item = service.set_completed(payload, request=request)
    return {'status': 'ok', 'response': asdict(updated_action_item)}

@bp.api_route('/highlights/comments/create', methods=['POST'], name='api.view_api.view_widgets.create_comment', dependencies=[Depends(require_login)], response_model=None)
def create_comment(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    creator_id = request.state.user.id
    payload = CommentCreate(**body_data)
    service = HighlightsService()
    comment = service.create_comment(creator_id, payload, request=request)
    return {'status': 'ok', 'response': asdict(comment)}

@bp.api_route('/highlights/comments/update', methods=['POST'], name='api.view_api.view_widgets.update_comment', dependencies=[Depends(require_login)], response_model=None)
def update_comment(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    user_id = request.state.user.id
    payload = CommentUpdate(**body_data)
    service = HighlightsService()
    updated_comment = service.update_comment(user_id, payload, request=request)
    return {'status': 'ok', 'response': asdict(updated_comment)}

@bp.api_route('/highlights/comments/delete', methods=['POST'], name='api.view_api.view_widgets.delete_comment', dependencies=[Depends(require_login)], response_model=None)
def delete_comment(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    user_id = request.state.user.id
    payload = CommentDelete(**body_data)
    service = HighlightsService()
    service.delete_comment(user_id, payload, request=request)
    return {'status': 'ok'}

@bp.api_route('/highlights/comments', methods=['GET', 'HEAD'], name='api.view_api.view_widgets.get_comments', dependencies=[Depends(require_login)], response_model=None)
def get_comments(request: Request, *, query_view_id: UUID | None=Query(None, alias='view_id'), query_index: int | None=Query(None, alias='index'), query_created_at: float | None=Query(None, alias='created_at')):
    query_created_at = str(query_created_at) if query_created_at is not None else None
    query_index = str(query_index) if query_index is not None else None
    query_view_id = str(query_view_id) if query_view_id is not None else None
    validate_parameter(query_view_id, UUID, 'query_view_id')
    validate_parameter(query_index, int, 'query_index')
    validate_parameter(query_created_at, float, 'query_created_at')
    view_id = UUID(query_view_id)
    index = int(query_index)
    highlight_created_at = float(query_created_at)
    service = HighlightsService()
    comments = service.get_comments(view_id, index, highlight_created_at)
    return {'status': 'ok', 'response': [asdict(c) for c in comments]}
bp.routes.sort(key=lambda r: ('{path:path}' in getattr(r, 'path', ''), sum((1 for c in getattr(r, 'path', '') if c == '{')), -len(getattr(r, 'path', ''))))
