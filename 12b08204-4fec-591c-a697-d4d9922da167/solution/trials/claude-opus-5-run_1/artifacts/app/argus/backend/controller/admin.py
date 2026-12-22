import logging

from fastapi import APIRouter, Request
from starlette.responses import Response

from argus.backend.controller.admin_api import bp as admin_api_bp
from argus.backend.models.web import UserRoles
from argus.backend.routing import READ_METHODS, attach
from argus.backend.service.user import check_roles, login_required
from argus.backend.templating import render_template

bp = APIRouter(prefix="/admin")
LOGGER = logging.getLogger(__name__)

attach(bp, admin_api_bp)

#: The role check runs before the login check, so a visitor who is not signed
#: in is sent home rather than to the login form.
_ADMIN_ONLY = [check_roles(UserRoles.Admin), login_required()]


@bp.api_route("/", methods=READ_METHODS, name="admin.index", dependencies=_ADMIN_ONLY)
def index(request: Request) -> Response:
    return render_template(request, "admin/index.html.j2", current_route="index")


@bp.api_route("/{path}", methods=READ_METHODS, name="admin.index", dependencies=_ADMIN_ONLY)
def index_path(request: Request, path: str) -> Response:
    return render_template(request, "admin/index.html.j2", current_route=path)
