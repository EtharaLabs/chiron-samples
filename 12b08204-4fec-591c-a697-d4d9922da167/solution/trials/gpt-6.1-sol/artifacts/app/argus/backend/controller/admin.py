from pydantic import BaseModel, ConfigDict
from fastapi import APIRouter, Request, Depends
from argus.backend.util.config import Config
from argus.backend.http import render_template, require_login, require_roles
import logging
import logging
from argus.backend.controller.admin_api import bp as admin_api_bp
from argus.backend.models.web import UserRoles
from argus.backend.http import ArgusRoute
bp = APIRouter(route_class=ArgusRoute, prefix='/admin')
bp.include_router(admin_api_bp)
LOGGER = logging.getLogger(__name__)

@bp.api_route('/', methods=['GET', 'HEAD'], name='admin.index', dependencies=[Depends(require_roles(UserRoles.Admin, api=False)), Depends(require_login)], response_model=None)
@bp.api_route('/{path}', methods=['GET', 'HEAD'], name='admin.index', dependencies=[Depends(require_roles(UserRoles.Admin, api=False)), Depends(require_login)], response_model=None)
def index(request: Request, path: str='index'):
    return render_template(request, 'admin/index.html.j2', current_route=path)
bp.routes.sort(key=lambda r: ('{path:path}' in getattr(r, 'path', ''), sum((1 for c in getattr(r, 'path', '') if c == '{')), -len(getattr(r, 'path', ''))))
