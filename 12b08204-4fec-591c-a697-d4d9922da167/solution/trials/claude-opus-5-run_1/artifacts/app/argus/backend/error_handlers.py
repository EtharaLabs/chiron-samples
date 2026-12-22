"""How an exception becomes a response.

The API answers with the error envelope, HTTP 200, so a client can tell an
application-level failure from a transport one. The browser UI answers with a
flashed message and a redirect, or with the generic error page. Which of those
applies is decided by the route that was serving the request, exactly as the
blueprint-scoped handlers of the previous stack decided it.
"""
import base64
from hashlib import sha256
import logging
import os
from threading import Lock
from traceback import format_exception

import cassandra.cluster
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import Response

from argus.backend.db import ScyllaCluster
from argus.backend.responses import (
    description_for,
    http_error_response,
    redirect,
)
from argus.backend.session import flash
from argus.backend.urls import endpoint_name, url_path_for
from argus.backend.util.encoders import ArgusJSONResponse

LOGGER = logging.getLogger(__name__)

#: Route-name prefixes whose failures are reported as the API error envelope.
API_ROUTE_PREFIXES = ("api.", "admin.admin_api.")

#: Scope key holding the decoded request payload, when a handler read one. Only
#: used to make an error log actionable.
REQUEST_PAYLOAD = "argus_request_payload"


class ResponseException(Exception):
    """Raised to answer with a ready-made response instead of continuing.

    A dependency cannot return a response, only refuse to let the handler run,
    so the guards raise this and the boundary sends what they built.
    """

    def __init__(self, response: Response) -> None:
        super().__init__(response.status_code)
        self.response = response


def abort(status_code: int) -> ResponseException:
    """Raise to answer with the generic error page for ``status_code``."""
    return ResponseException(http_error_response(status_code, description_for(status_code)))


class APIException(Exception):
    pass


class DataValidationError(APIException):
    pass


class NotFound(Exception):
    """A resource that does not exist, reported the way HTTP 404 reads."""

    def __str__(self) -> str:
        return f"404 Not Found: {description_for(404)}"


def is_api_route(request: Request) -> bool:
    name = endpoint_name(request)
    return bool(name) and name.startswith(API_ROUTE_PREFIXES)


class DBErrorHandler():
    DB_ERROR_COUNTER = 0
    DB_ERROR_THRESHOLD = 10
    RESTART_LOCK = Lock()

    @classmethod
    def handle_db_errors(cls, exception: Exception):
        with cls.RESTART_LOCK:
            cls.DB_ERROR_COUNTER +=1
            LOGGER.error("Received error from db cluster.", exc_info=True)
            if cls.DB_ERROR_COUNTER > cls.DB_ERROR_THRESHOLD:
                LOGGER.warning("Reconnecting the cluster as we've exceeded cassandra error counter...")
                ScyllaCluster.get().reconnect()
                cls.DB_ERROR_COUNTER = 0
                return {
                    "status": "success",
                    "response": f"Cluster seems down. Reconnect successful. Please attempt the request again."
                }

            return {
                "status": "error",
                "response": f"Cluster seems down. Attempting reconnect in {cls.DB_ERROR_THRESHOLD - cls.DB_ERROR_COUNTER} tries."
            }


def handle_api_exception(request: Request, exception: Exception):
    trace_id = base64.encodebytes(sha256(os.urandom(64)).digest()).decode(encoding="utf-8").strip()
    response_code = 200
    endpoint = endpoint_name(request)
    payload = request.scope.get(REQUEST_PAYLOAD, "<not read>")
    if issubclass(exception.__class__, APIException):
        LOGGER.info("[TraceId: %s] Endpoint %s responded with error %s: %s", trace_id,
                    endpoint, exception.__class__.__name__, str(exception))
        LOGGER.info("[TraceId: %s] Headers\n%s", trace_id, request.headers)
        LOGGER.info("[TraceId: %s] Request Data Start\n%s\nRequest Data End", trace_id, payload)
    else:
        LOGGER.error("[TraceId: %s] Exception in %s\n%s", trace_id,
                     endpoint, "".join(format_exception(exception)))
        LOGGER.error("[TraceId: %s] Headers\n%s", trace_id, request.headers)
        LOGGER.error("[TraceId: %s] Request Data Start\n%s\nRequest Data End", trace_id, payload)

    return ({
        "status": "error",
        "response": {
            "trace_id": trace_id,
            "exception": exception.__class__.__name__,
            "message": str(exception),
            "arguments": exception.args
        }
    }, response_code)


def handle_profile_exception(request: Request, exception: Exception) -> Response:
    flash(request, message=" ".join(str(arg) for arg in exception.args), category="error")
    return redirect(url_path_for("main.profile"))


def handle_view_not_found(request: Request, exception: Exception) -> Response:
    flash(request, message=str(exception), category="error")
    return redirect(url_path_for("main.views"))


def api_error_response(request: Request, exception: Exception) -> Response:
    body, status_code = handle_api_exception(request, exception)
    try:
        return ArgusJSONResponse(body, status_code=status_code)
    except (TypeError, ValueError) as encoding_error:
        # The exception carries an argument that does not survive JSON
        # encoding. Failing to report it is itself reportable, so the envelope
        # describes that failure rather than the request falling through to a
        # generic server error.
        from argus.backend.metrics import UNENCODABLE_RESPONSE
        request.scope[UNENCODABLE_RESPONSE] = True
        body, status_code = handle_api_exception(request, encoding_error)
        return ArgusJSONResponse(body, status_code=status_code)


def build_error_response(request: Request, exception: Exception) -> Response:
    """Turn ``exception`` into the response its route would have produced."""
    # Deferred to avoid a cycle: the user service raises exceptions handled here.
    from argus.backend.service.user import UserServiceException
    from argus.backend.service.views import UserViewException

    if isinstance(exception, ResponseException):
        return exception.response

    if is_api_route(request):
        return api_error_response(request, exception)

    name = endpoint_name(request)
    if isinstance(exception, HTTPException):
        headers = dict(exception.headers or {})
        return http_error_response(
            exception.status_code,
            description_for(exception.status_code),
            headers=headers or None,
        )

    if isinstance(exception, (cassandra.cluster.NoHostAvailable, cassandra.cluster.NoConnectionsAvailable)):
        return ArgusJSONResponse(DBErrorHandler.handle_db_errors(exception))

    page_scope = (name or "").startswith(("main.", "auth."))
    if page_scope and isinstance(exception, UserServiceException):
        return handle_profile_exception(request, exception)
    if (name or "").startswith("main.") and isinstance(exception, UserViewException):
        return handle_view_not_found(request, exception)

    LOGGER.error("Unhandled exception in %s\n%s", name, "".join(format_exception(exception)))
    from argus.backend.metrics import UNHANDLED_EXCEPTION
    request.scope[UNHANDLED_EXCEPTION] = True
    return http_error_response(500, description_for(500))
