import logging

from fastapi import APIRouter, Body, Query
from starlette.responses import Response

from argus.backend.context import get_current_user
from argus.backend.routing import READ_METHODS
from argus.backend.service.notification_manager import NotificationManagerService
from argus.backend.service.user import api_login_required
from argus.backend.util.encoders import ArgusJSONResponse

bp = APIRouter(prefix="/notifications")
LOGGER = logging.getLogger(__name__)


@bp.api_route("/get", methods=READ_METHODS, name="api.notifications.get_notification",
              dependencies=[api_login_required()])
def get_notification(id: str = Query("")) -> Response:
    if not id:
        raise Exception("No notification id provided")
    service = NotificationManagerService()
    notification = service.get_notificaton(
        receiver=get_current_user().id, notification_id=id)
    return ArgusJSONResponse({
        "status": "ok",
        "response": notification.to_dict()
    })


@bp.api_route("/get_unread", methods=READ_METHODS, name="api.notifications.get_unread_count",
              dependencies=[api_login_required()])
def get_unread_count() -> Response:
    service = NotificationManagerService()
    unread_count = service.get_unread_count(receiver=get_current_user().id)
    return ArgusJSONResponse({
        "status": "ok",
        "response": unread_count
    })


@bp.api_route("/summary", methods=READ_METHODS, name="api.notifications.get_summary",
              dependencies=[api_login_required()])
def get_summary(afterId: str | None = Query(None), limit: int | None = Query(None)) -> Response:
    service = NotificationManagerService()
    notifications = service.get_notifications(
        receiver=get_current_user().id,
        limit=limit if limit else 20,
        after=afterId
    )
    return ArgusJSONResponse({
        "status": "ok",
        "response": [n.to_dict_short_summary() for n in notifications]
    })


@bp.post("/read", name="api.notifications.read_notification",
         dependencies=[api_login_required()])
def read_notification(payload: dict = Body(...)) -> Response:
    service = NotificationManagerService()
    status = service.read_notification(
        receiver=get_current_user().id, notification_id=payload["id"])

    return ArgusJSONResponse({
        "status": "ok",
        "response": status
    })
