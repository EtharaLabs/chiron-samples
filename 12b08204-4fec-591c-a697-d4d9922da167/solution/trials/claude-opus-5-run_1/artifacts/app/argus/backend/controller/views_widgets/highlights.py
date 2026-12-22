from dataclasses import asdict
from uuid import UUID

from fastapi import APIRouter, Body, Query
from starlette.responses import Response

from argus.backend.context import get_current_user
from argus.backend.routing import READ_METHODS
from argus.backend.service.user import api_login_required
from argus.backend.service.views_widgets.highlights import (
    HighlightCreate,
    HighlightsService,
    HighlightArchive,
    HighlightUpdate,
    HighlightSetAssignee,
    HighlightSetCompleted,
    CommentUpdate,
    CommentDelete,
    CommentCreate,
    HighlightGroupCreate,
)
from argus.backend.util.encoders import ArgusJSONResponse

bp = APIRouter(prefix="/widgets")


@bp.post("/highlights/create", name="api.view_api.view_widgets.create_highlight",
         dependencies=[api_login_required()])
def create_highlight(payload: dict = Body(...)) -> Response:
    creator_id = get_current_user().id
    service = HighlightsService()
    highlight = service.create(creator_id, HighlightCreate(**payload))
    return ArgusJSONResponse({"status": "ok", "response": asdict(highlight)})


@bp.post("/highlights/create_group", name="api.view_api.view_widgets.create_highlight_group",
         dependencies=[api_login_required()])
def create_highlight_group(payload: dict = Body(...)) -> Response:
    creator_id = get_current_user().id
    service = HighlightsService()
    action_items = service.create_group(creator_id, HighlightGroupCreate(**payload))
    return ArgusJSONResponse({"status": "ok", "response": [asdict(action) for action in action_items]})


@bp.api_route("/highlights", methods=READ_METHODS,
              name="api.view_api.view_widgets.get_highlights", dependencies=[api_login_required()])
def get_highlights(view_id: UUID = Query(...), index: int = Query(...)) -> Response:
    service = HighlightsService()
    highlights, action_items = service.get_highlights(view_id, index)
    return ArgusJSONResponse({
        "status": "ok",
        "response": {
            "highlights": [asdict(h) for h in highlights],
            "action_items": [asdict(a) for a in action_items],
        },
    })


@bp.post("/highlights/archive", name="api.view_api.view_widgets.archive_highlight",
         dependencies=[api_login_required()])
def archive_highlight(payload: dict = Body(...)) -> Response:
    service = HighlightsService()
    service.archive_highlight(HighlightArchive(**payload))
    return ArgusJSONResponse({"status": "ok"})


@bp.post("/highlights/unarchive", name="api.view_api.view_widgets.unarchive_highlight",
         dependencies=[api_login_required()])
def unarchive_highlight(payload: dict = Body(...)) -> Response:
    service = HighlightsService()
    service.unarchive_highlight(HighlightArchive(**payload))
    return ArgusJSONResponse({"status": "ok"})


@bp.post("/highlights/update", name="api.view_api.view_widgets.update_highlight",
         dependencies=[api_login_required()])
def update_highlight(payload: dict = Body(...)) -> Response:
    service = HighlightsService()
    updated_highlight = service.update_highlight(get_current_user().id, HighlightUpdate(**payload))
    return ArgusJSONResponse({"status": "ok", "response": asdict(updated_highlight)})


@bp.post("/highlights/set_assignee", name="api.view_api.view_widgets.set_assignee",
         dependencies=[api_login_required()])
def set_assignee(payload: dict = Body(...)) -> Response:
    request_payload = HighlightSetAssignee(**payload)
    service = HighlightsService()
    updated_action_item = service.set_assignee(request_payload)
    if request_payload.assignee_id:
        user = get_current_user()
        service.send_action_notification(
            sender_id=user.id, username=user.username, view_id=request_payload.view_id,
            assignee_id=request_payload.assignee_id, action=updated_action_item.content)
    return ArgusJSONResponse({"status": "ok", "response": asdict(updated_action_item)})


@bp.post("/highlights/set_completed", name="api.view_api.view_widgets.set_completed",
         dependencies=[api_login_required()])
def set_completed(payload: dict = Body(...)) -> Response:
    service = HighlightsService()
    updated_action_item = service.set_completed(HighlightSetCompleted(**payload))
    return ArgusJSONResponse({"status": "ok", "response": asdict(updated_action_item)})


@bp.post("/highlights/comments/create", name="api.view_api.view_widgets.create_comment",
         dependencies=[api_login_required()])
def create_comment(payload: dict = Body(...)) -> Response:
    creator_id = get_current_user().id
    service = HighlightsService()
    comment = service.create_comment(creator_id, CommentCreate(**payload))
    return ArgusJSONResponse({"status": "ok", "response": asdict(comment)})


@bp.post("/highlights/comments/update", name="api.view_api.view_widgets.update_comment",
         dependencies=[api_login_required()])
def update_comment(payload: dict = Body(...)) -> Response:
    user_id = get_current_user().id
    service = HighlightsService()
    updated_comment = service.update_comment(user_id, CommentUpdate(**payload))
    return ArgusJSONResponse({"status": "ok", "response": asdict(updated_comment)})


@bp.post("/highlights/comments/delete", name="api.view_api.view_widgets.delete_comment",
         dependencies=[api_login_required()])
def delete_comment(payload: dict = Body(...)) -> Response:
    user_id = get_current_user().id
    service = HighlightsService()
    service.delete_comment(user_id, CommentDelete(**payload))
    return ArgusJSONResponse({"status": "ok"})


@bp.api_route("/highlights/comments", methods=READ_METHODS,
              name="api.view_api.view_widgets.get_comments", dependencies=[api_login_required()])
def get_comments(
    view_id: UUID = Query(...),
    index: int = Query(...),
    created_at: float = Query(...),
) -> Response:
    service = HighlightsService()
    comments = service.get_comments(view_id, index, created_at)
    return ArgusJSONResponse({"status": "ok", "response": [asdict(c) for c in comments]})
