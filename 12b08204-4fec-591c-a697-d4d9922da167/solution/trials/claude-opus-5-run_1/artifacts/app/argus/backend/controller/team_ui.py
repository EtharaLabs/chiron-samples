import logging

from fastapi import APIRouter, Request
from starlette.responses import Response

from argus.backend.routing import READ_METHODS
from argus.backend.service.user import login_required
from argus.backend.templating import render_template

LOGGER = logging.getLogger(__name__)

bp = APIRouter(prefix="/teams")


@bp.api_route("/", methods=READ_METHODS, name="main.teams.index",
              dependencies=[login_required()])
def index(request: Request) -> Response:
    return render_template(request, "teams.html.j2")
