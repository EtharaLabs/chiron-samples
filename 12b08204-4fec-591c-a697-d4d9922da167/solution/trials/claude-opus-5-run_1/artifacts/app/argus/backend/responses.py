"""Response helpers shared by the page and API layers.

The browser UI is unchanged by the move to FastAPI, which means the small
HTML documents the old stack produced for redirects and for the generic HTTP
errors are part of the application's observable behaviour. They are produced
here instead of by a framework.
"""
from html import escape
from http import HTTPStatus

from starlette.responses import Response

HTML_MEDIA_TYPE = "text/html; charset=utf-8"


def status_text(status_code: int) -> str:
    """``"200 OK"``-style status line used as a Prometheus label value."""
    try:
        phrase = HTTPStatus(status_code).phrase
    except ValueError:
        return f"{status_code} UNKNOWN"
    return f"{status_code} {phrase.upper()}"


def status_name(status_code: int) -> str:
    """Human name of a status code, e.g. ``Not Found`` for 404."""
    try:
        return HTTPStatus(status_code).phrase
    except ValueError:
        return "Unknown Error"


def redirect(location: str, code: int = 302) -> Response:
    """A redirect carrying the same tiny HTML document as the previous stack."""
    html_location = escape(location)
    body = (
        "<!doctype html>\n"
        "<html lang=en>\n"
        "<title>Redirecting...</title>\n"
        "<h1>Redirecting...</h1>\n"
        "<p>You should be redirected automatically to the target URL: "
        f'<a href="{html_location}">{html_location}</a>. If not, click the link.\n'
    )
    return Response(
        content=body,
        status_code=code,
        media_type=HTML_MEDIA_TYPE,
        headers={"Location": location},
    )


def http_error_response(status_code: int, description: str, headers: dict | None = None) -> Response:
    """The generic error page for a bare HTTP status (404, 405, 500, ...)."""
    name = status_name(status_code)
    body = (
        "<!doctype html>\n"
        "<html lang=en>\n"
        f"<title>{status_code} {name}</title>\n"
        f"<h1>{name}</h1>\n"
        f"<p>{escape(description)}</p>\n"
    )
    return Response(
        content=body,
        status_code=status_code,
        media_type=HTML_MEDIA_TYPE,
        headers=headers,
    )


BAD_REQUEST_DESCRIPTION = (
    "The browser (or proxy) sent a request that this server could not understand."
)
NOT_FOUND_DESCRIPTION = (
    "The requested URL was not found on the server. If you entered the URL "
    "manually please check your spelling and try again."
)
METHOD_NOT_ALLOWED_DESCRIPTION = "The method is not allowed for the requested URL."
INTERNAL_SERVER_ERROR_DESCRIPTION = (
    "The server encountered an internal error and was unable to complete your "
    "request. Either the server is overloaded or there is an error in the "
    "application."
)
FORBIDDEN_DESCRIPTION = (
    "You don't have the permission to access the requested resource. It is "
    "either read-protected or not readable by the server."
)

_DESCRIPTIONS = {
    400: BAD_REQUEST_DESCRIPTION,
    403: FORBIDDEN_DESCRIPTION,
    404: NOT_FOUND_DESCRIPTION,
    405: METHOD_NOT_ALLOWED_DESCRIPTION,
    500: INTERNAL_SERVER_ERROR_DESCRIPTION,
}


def description_for(status_code: int) -> str:
    return _DESCRIPTIONS.get(status_code, status_name(status_code))
