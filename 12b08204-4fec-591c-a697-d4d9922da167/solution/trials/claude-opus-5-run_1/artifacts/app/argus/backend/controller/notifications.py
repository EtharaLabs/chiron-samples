from fastapi import APIRouter, Request
from starlette.responses import Response

from argus.backend.routing import READ_METHODS
from argus.backend.service.user import login_required
from argus.backend.templating import render_template

bp = APIRouter(prefix="/notifications")


@bp.api_route("/", methods=READ_METHODS, name="main.notifications.index",
              dependencies=[login_required()])
def index(request: Request) -> Response:
    return render_template(request, "profile_notifications.html.j2")
