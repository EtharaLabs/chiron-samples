from pydantic import BaseModel, ConfigDict
from fastapi import APIRouter, Request, Depends
from argus.backend.util.config import Config
from argus.backend.http import render_template, require_login
import logging
from argus.backend.http import ArgusRoute
bp = APIRouter(route_class=ArgusRoute, prefix='/notifications')

@bp.api_route('/', methods=['GET', 'HEAD'], name='main.notifications.index', dependencies=[Depends(require_login)], response_model=None)
def index(request: Request):
    return render_template(request, 'profile_notifications.html.j2')
bp.routes.sort(key=lambda r: ('{path:path}' in getattr(r, 'path', ''), sum((1 for c in getattr(r, 'path', '') if c == '{')), -len(getattr(r, 'path', ''))))
