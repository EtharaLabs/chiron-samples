from pydantic import BaseModel, ConfigDict
from argus.backend.http import validate_json_content, validate_parameter
from fastapi import APIRouter, Request, Query, Body, Depends
from argus.backend.util.config import Config
from argus.backend.http import require_login
import logging
import logging
from argus.backend.error_handlers import handle_api_exception
from argus.backend.service.notification_manager import NotificationManagerService
from argus.backend.http import ArgusRoute
bp = APIRouter(route_class=ArgusRoute, prefix='/notifications')
LOGGER = logging.getLogger(__name__)

@bp.api_route('/get', methods=['GET', 'HEAD'], name='api.notifications.get_notification', dependencies=[Depends(require_login)], response_model=None)
def get_notification(request: Request, *, query_id: str | None=Query(..., alias='id')):
    notification_id = query_id
    if not notification_id:
        raise Exception('No notification id provided')
    service = NotificationManagerService()
    notification = service.get_notificaton(receiver=request.state.user.id, notification_id=notification_id)
    return {'status': 'ok', 'response': notification.to_dict()}

@bp.api_route('/get_unread', methods=['GET', 'HEAD'], name='api.notifications.get_unread_count', dependencies=[Depends(require_login)], response_model=None)
def get_unread_count(request: Request):
    service = NotificationManagerService()
    unread_count = service.get_unread_count(receiver=request.state.user.id, request=request)
    return {'status': 'ok', 'response': unread_count}

@bp.api_route('/summary', methods=['GET', 'HEAD'], name='api.notifications.get_summary', dependencies=[Depends(require_login)], response_model=None)
def get_summary(request: Request, *, query_afterId: str | None=Query(None, alias='afterId'), query_limit: int | None=Query(None, alias='limit')):
    query_limit = str(query_limit) if query_limit is not None else None
    validate_parameter(query_limit, int, 'query_limit')
    after = query_afterId
    limit = query_limit
    limit = int(limit) if limit else 20
    service = NotificationManagerService()
    notifications = service.get_notifications(receiver=request.state.user.id, limit=limit, after=after)
    return {'status': 'ok', 'response': [n.to_dict_short_summary() for n in notifications]}

class ReadNotificationBody(BaseModel):
    model_config = ConfigDict(extra='allow')
    id: object

@bp.api_route('/read', methods=['POST'], name='api.notifications.read_notification', dependencies=[Depends(require_login)], response_model=None)
def read_notification(request: Request, *, body_data: ReadNotificationBody=Body(...)):
    body_data = body_data.model_dump()
    validate_json_content(request)
    payload = body_data
    service = NotificationManagerService()
    status = service.read_notification(receiver=request.state.user.id, notification_id=payload['id'], request=request)
    return {'status': 'ok', 'response': status}
bp.routes.sort(key=lambda r: ('{path:path}' in getattr(r, 'path', ''), sum((1 for c in getattr(r, 'path', '') if c == '{')), -len(getattr(r, 'path', ''))))
