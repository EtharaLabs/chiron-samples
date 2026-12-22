"""The Jinja environment and the shared context every page is rendered with.

Page handlers return :func:`render_template`; they never assemble the common
bits of a page themselves. The current user, the session, the configuration,
the flashed-message queue and the URL builder all arrive through
``context_processors``, so a handler only passes what is specific to its page.
"""
import jinja2
from starlette.requests import Request
from starlette.responses import Response
from starlette.templating import Jinja2Templates

from argus.backend.context import get_current_user
from argus.backend.session import get_flashed_messages
from argus.backend.template_filters import export_filters
from argus.backend.urls import url_path_for
from argus.backend.util.config import CONFIG_VIEW
from argus.backend.util.encoders import argus_json_dumps

TEMPLATE_DIRECTORY = "templates"

#: Extensions whose contents are HTML-escaped on interpolation. ``.j2``
#: templates are rendered verbatim, as they always have been.
AUTOESCAPE_SUFFIXES = (".html", ".htm", ".xml", ".xhtml", ".svg")


def select_autoescape(template_name: str | None) -> bool:
    if template_name is None:
        return True
    return template_name.endswith(AUTOESCAPE_SUFFIXES)


def _shared_context(request: Request) -> dict:
    """Everything every page needs, regardless of which handler produced it."""
    return {
        "current_user": get_current_user(),
        "session": request.session,
        "config": CONFIG_VIEW,
        "url_for": url_path_for,
        "get_flashed_messages": lambda **kwargs: get_flashed_messages(request, **kwargs),
    }


def _build_environment(directory: str = TEMPLATE_DIRECTORY) -> jinja2.Environment:
    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(directory),
        autoescape=select_autoescape,
    )
    env.policies["json.dumps_function"] = argus_json_dumps
    env.globals["config"] = CONFIG_VIEW
    env.globals["url_for"] = url_path_for
    for filter_func in export_filters():
        env.filters[filter_func.filter_name] = filter_func
    return env


templates = Jinja2Templates(env=_build_environment(), context_processors=[_shared_context])


def render_template(request: Request, template_name: str, status_code: int = 200, **context) -> Response:
    """Render ``template_name`` as the response to ``request``."""
    return templates.TemplateResponse(request, template_name, context, status_code=status_code)


def render_standalone(template_name: str, **context) -> str:
    """Render a template with no request behind it.

    Notification bodies and e-mail reports are rendered this way: they are
    documents the application stores or mails, not responses.
    """
    return templates.get_template(template_name).render(**context)
