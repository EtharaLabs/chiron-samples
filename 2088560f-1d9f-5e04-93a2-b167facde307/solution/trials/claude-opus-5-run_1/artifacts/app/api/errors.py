"""The error envelope used by every error response, and the exception
handlers that produce it."""

from http import HTTPStatus

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.exceptions import HTTPException

from api.config import settings
from api.responses import APIJSONResponse

# The status codes that the API returns, with the message and description
# that the original application included in its error responses.
HTTP_ERRORS = {
    400: (
        'Bad Request',
        'The browser (or proxy) sent a request that this server could not '
        'understand.',
    ),
    401: (
        'Unauthorized',
        'The server could not verify that you are authorized to access the '
        'URL requested. You either supplied the wrong credentials (e.g. a '
        "bad password), or your browser doesn't understand how to supply "
        'the credentials required.',
    ),
    403: (
        'Forbidden',
        "You don't have the permission to access the requested resource. It "
        'is either read-protected or not readable by the server.',
    ),
    404: (
        'Not Found',
        'The requested URL was not found on the server. If you entered the '
        'URL manually please check your spelling and try again.',
    ),
    405: (
        'Method Not Allowed',
        'The method is not allowed for the requested URL.',
    ),
    406: (
        'Not Acceptable',
        'The resource identified by the request is only capable of '
        'generating response entities which have content characteristics '
        'not acceptable according to the accept headers sent in the '
        'request.',
    ),
    409: (
        'Conflict',
        'A conflict happened while processing the request. The resource '
        'might have been modified while the request was being processed.',
    ),
    410: (
        'Gone',
        'The requested URL is no longer available on this server and there '
        'is no forwarding address. If you followed a link from a foreign '
        'page, please contact the author of this page.',
    ),
    413: (
        'Request Entity Too Large',
        'The data value transmitted exceeds the capacity limit.',
    ),
    415: (
        'Unsupported Media Type',
        'The server does not support the media type transmitted in the '
        'request.',
    ),
    422: (
        'Unprocessable Entity',
        'The request was well-formed but was unable to be followed due to '
        'semantic errors.',
    ),
    429: (
        'Too Many Requests',
        'This user has exceeded an allotted request count. Try again later.',
    ),
    500: (
        'Internal Server Error',
        'The server encountered an internal error and was unable to '
        'complete your request. Either the server is overloaded or there is '
        'an error in the application.',
    ),
    501: (
        'Not Implemented',
        'The server does not support the action requested by the browser.',
    ),
    503: (
        'Service Unavailable',
        'The server is temporarily unable to service your request due to '
        'maintenance downtime or capacity problems. Please try again later.',
    ),
}


def error_name_and_description(code):
    try:
        return HTTP_ERRORS[code]
    except KeyError:  # pragma: no cover
        try:
            return HTTPStatus(code).phrase, ''
        except ValueError:
            return 'Unknown Error', ''


class APIError(HTTPException):
    """An error that is returned to the client with the error envelope.

    Unlike the HTTP exceptions that FastAPI itself raises, the headers given
    here are included in the response.
    """

    def __init__(self, status_code, headers=None):
        super().__init__(status_code=status_code, headers=headers)


def abort(status_code, headers=None):
    raise APIError(status_code, headers=headers)


def error_response(code, headers=None):
    message, description = error_name_and_description(code)
    return APIJSONResponse({
        'code': code,
        'message': message,
        'description': description,
    }, status_code=code, headers=headers)


def validation_error_response(messages, code=400):
    return APIJSONResponse({
        'code': code,
        'message': 'Validation Error',
        'description': ('The server found one or more errors in the '
                        'information that you sent.'),
        'errors': messages,
    }, status_code=code)


# Translation of the validation errors that pydantic reports into the
# messages that the original application returned.
_ERROR_MESSAGES = {
    'missing': 'Missing data for required field.',
    'extra_forbidden': 'Unknown field.',
    'string_type': 'Not a valid string.',
    'string_unicode': 'Not a valid string.',
    'int_type': 'Not a valid integer.',
    'int_parsing': 'Not a valid integer.',
    'int_parsing_size': 'Not a valid integer.',
    'int_from_float': 'Not a valid integer.',
    'float_type': 'Not a valid number.',
    'float_parsing': 'Not a valid number.',
    'bool_type': 'Not a valid boolean.',
    'bool_parsing': 'Not a valid boolean.',
    'datetime_type': 'Not a valid datetime.',
    'datetime_parsing': 'Not a valid datetime.',
    'datetime_from_date_parsing': 'Not a valid datetime.',
    'datetime_object_invalid': 'Not a valid datetime.',
    'datetime_future': 'Not a valid datetime.',
    'datetime_past': 'Not a valid datetime.',
}

_LOCATIONS = {'body': 'json', 'query': 'query', 'path': 'path',
              'header': 'headers', 'cookie': 'cookies'}


def _messages_for(error):
    """Return the list of messages for a single pydantic error."""
    if error['type'] == 'value_error':
        original = (error.get('ctx') or {}).get('error')
        messages = getattr(original, 'messages', None)
        if messages is not None:
            return list(messages)
        message = str(original) if original is not None else error['msg']
        return [message]
    if error['type'] in ('string_type', 'int_type', 'float_type', 'bool_type',
                         'datetime_type', 'list_type', 'dict_type') and \
            error.get('input', ...) is None:
        return ['Field may not be null.']
    return [_ERROR_MESSAGES.get(error['type'], error['msg'])]


def _body_model_fields(request):
    """The names and required flags of the fields of the body model of the
    route that is handling this request."""
    route = request.scope.get('route')
    body_field = getattr(route, 'body_field', None)
    field_info = getattr(body_field, 'field_info', None)
    model = getattr(field_info, 'annotation', None)
    fields = getattr(model, 'model_fields', None)
    if not fields:
        return {}
    return {name: field.is_required() for name, field in fields.items()}


def _missing_body_errors(request):
    """The errors the original returned when no JSON object was sent at
    all: one missing field error for each required field."""
    return {name: ['Missing data for required field.']
            for name, required in _body_model_fields(request).items()
            if required}


def validation_exception_handler(request: Request,
                                 exc: RequestValidationError):
    messages = {}
    for error in exc.errors():
        location = error['loc'][0] if error['loc'] else 'body'
        if error['type'] == 'json_invalid':
            # the request body was not valid JSON at all
            return error_response(400)
        where = _LOCATIONS.get(location, location)
        path = error['loc'][1:]
        if location == 'body' and not path:
            if error['type'] == 'missing' or \
                    isinstance(error.get('input'), bytes):
                # no JSON object was sent with the request
                body_errors = _missing_body_errors(request)
                if body_errors:
                    messages.setdefault(where, {}).update(body_errors)
                continue
            field = '_schema'
            messages.setdefault(where, {}).setdefault(field, []).append(
                'Invalid input type.')
            continue
        field = '.'.join(str(part) for part in path) or '_schema'
        messages.setdefault(where, {}).setdefault(field, []).extend(
            _messages_for(error))
    if not messages:  # pragma: no cover
        return error_response(400)
    return validation_error_response(messages)


def http_exception_handler(request: Request, exc: HTTPException):
    headers = exc.headers if isinstance(exc, APIError) else None
    return error_response(exc.status_code, headers=headers)


def integrity_error_handler(request: Request,
                            exc: IntegrityError):  # pragma: no cover
    return APIJSONResponse({
        'code': 400,
        'message': 'Database integrity error',
        'description': str(exc.orig),
    }, status_code=400)


def sqlalchemy_error_handler(request: Request, exc: SQLAlchemyError):
    if settings.DEBUG is True:  # pragma: no cover
        return APIJSONResponse({
            'code': 500,
            'message': 'Database error',
            'description': str(exc),
        }, status_code=500)
    return error_response(500)


def unhandled_exception_handler(request: Request, exc: Exception):
    return error_response(500)


def register_error_handlers(app):
    app.add_exception_handler(RequestValidationError,
                              validation_exception_handler)
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(IntegrityError, integrity_error_handler)
    app.add_exception_handler(SQLAlchemyError, sqlalchemy_error_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
