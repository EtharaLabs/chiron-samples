from argus.backend.http import required_form_value
from pydantic import BaseModel, ConfigDict
from fastapi import APIRouter, Request, Depends
from argus.backend.util.config import Config
from argus.backend.http import render_template, require_login
import logging
import logging
from uuid import UUID
from argus.backend.controller.notifications import bp as notifications_bp
from argus.backend.models.web import WebFileStorage
from argus.backend.service.user import UserService
LOGGER = logging.getLogger(__name__)
from argus.backend.http import ArgusRoute
bp = APIRouter(route_class=ArgusRoute, prefix='/teams')

@bp.api_route('/', methods=['GET', 'HEAD'], name='main.teams.index', dependencies=[Depends(require_login)], response_model=None)
def index(request: Request):
    return render_template(request, 'teams.html.j2')
bp.routes.sort(key=lambda r: ('{path:path}' in getattr(r, 'path', ''), sum((1 for c in getattr(r, 'path', '') if c == '{')), -len(getattr(r, 'path', ''))))
