"""The OpenAPI document and the documentation page.

The document states the same API contract that the original application
documented: the title, version, tags, security schemes and server, and for
every operation its id, tags, summary, description, security scheme,
parameters, request body and responses.
"""

import os

from jinja2 import Environment, FileSystemLoader, select_autoescape

from api import posts as posts_module
from api import tokens as tokens_module
from api import users as users_module
from api.config import settings

docs_env = Environment(
    loader=FileSystemLoader(os.path.join(os.path.dirname(__file__), 'docs')),
    autoescape=select_autoescape(['html', 'htm', 'xml']),
)

DOCS_UIS = ['swagger_ui', 'redoc', 'rapidoc', 'elements']


def docs_page(title, spec_url):
    if settings.APIFAIRY_UI not in DOCS_UIS:
        raise RuntimeError(f'Invalid documentation UI {settings.APIFAIRY_UI}')
    return docs_env.get_template(settings.APIFAIRY_UI + '.html').render(
        title=title, spec_url=spec_url)


def _ref(name):
    return {'$ref': f'#/components/schemas/{name}'}


def _json_response(description, schema=None):
    response = {}
    if schema is not None:
        response['content'] = {'application/json': {'schema': _ref(schema)}}
    response['description'] = description
    return response


def _body(schema):
    return {
        'content': {'application/json': {'schema': _ref(schema)}},
        'required': True,
    }


_PATH_ID = {'in': 'path', 'name': 'id', 'schema': {'type': 'integer'},
            'required': True}
_PATH_USERNAME = {'in': 'path', 'name': 'username',
                  'schema': {'type': 'string'}, 'required': True}
_PATH_PROVIDER = {'in': 'path', 'name': 'provider',
                  'schema': {'type': 'string'}, 'required': True}


def _pagination_params(after_schema):
    return [
        {'in': 'query', 'name': 'limit', 'schema': {'type': 'integer'},
         'required': False},
        {'in': 'query', 'name': 'offset', 'schema': {'type': 'integer'},
         'required': False},
        {'in': 'query', 'name': 'after', 'schema': after_schema,
         'required': False},
    ]


_STRING_PAGINATION = _pagination_params({'type': 'string',
                                         'writeOnly': True})
_DATETIME_PAGINATION = _pagination_params({'type': 'string',
                                           'format': 'date-time',
                                           'writeOnly': True})

_TOKEN_AUTH = [{'token_auth': []}]
_BASIC_AUTH = [{'basic_auth': []}]


# Every operation of the API. The summary and the description of each one
# come from the docstring of the function that implements it.
OPERATIONS = [
    {
        'path': '/api/me', 'method': 'get', 'tag': 'Users',
        'operation_id': 'users_me', 'endpoint': users_module.me,
        'security': _TOKEN_AUTH,
        'responses': {'200': _json_response('OK', 'User')},
    },
    {
        'path': '/api/me', 'method': 'put', 'tag': 'Users',
        'operation_id': 'users_put', 'endpoint': users_module.put,
        'security': _TOKEN_AUTH, 'body': 'UpdateUserUpdate',
        'responses': {'200': _json_response('OK', 'User')},
    },
    {
        'path': '/api/feed', 'method': 'get', 'tag': 'Posts',
        'operation_id': 'posts_feed', 'endpoint': posts_module.feed,
        'security': _TOKEN_AUTH, 'parameters': _DATETIME_PAGINATION,
        'responses': {'200': _json_response('OK', 'PaginatedPost')},
    },
    {
        'path': '/api/users', 'method': 'get', 'tag': 'Users',
        'operation_id': 'users_all', 'endpoint': users_module.all,
        'security': _TOKEN_AUTH, 'parameters': _STRING_PAGINATION,
        'responses': {'200': _json_response('OK', 'PaginatedUser')},
    },
    {
        'path': '/api/users', 'method': 'post', 'tag': 'Users',
        'operation_id': 'users_new', 'endpoint': users_module.new,
        'body': 'User',
        'responses': {'201': _json_response('Created', 'User')},
    },
    {
        'path': '/api/posts', 'method': 'get', 'tag': 'Posts',
        'operation_id': 'posts_all', 'endpoint': posts_module.all,
        'security': _TOKEN_AUTH, 'parameters': _DATETIME_PAGINATION,
        'responses': {'200': _json_response('OK', 'PaginatedPost')},
    },
    {
        'path': '/api/posts', 'method': 'post', 'tag': 'Posts',
        'operation_id': 'posts_new', 'endpoint': posts_module.new,
        'security': _TOKEN_AUTH, 'body': 'Post',
        'responses': {'201': _json_response('Created', 'Post')},
    },
    {
        'path': '/api/tokens', 'method': 'post', 'tag': 'Tokens',
        'operation_id': 'tokens_new', 'endpoint': tokens_module.new,
        'security': _BASIC_AUTH,
        'responses': {
            '200': _json_response('OK', 'Token'),
            '401': _json_response('Invalid username or password'),
        },
    },
    {
        'path': '/api/tokens', 'method': 'put', 'tag': 'Tokens',
        'operation_id': 'tokens_refresh', 'endpoint': tokens_module.refresh,
        'body': 'Token',
        'responses': {
            '200': _json_response('Newly issued access and refresh tokens',
                                  'Token'),
            '401': _json_response('Invalid access or refresh token'),
        },
    },
    {
        'path': '/api/tokens', 'method': 'delete', 'tag': 'Tokens',
        'operation_id': 'tokens_revoke', 'endpoint': tokens_module.revoke,
        'security': _TOKEN_AUTH,
        'responses': {
            '204': _json_response('Token revoked', 'Empty'),
            '401': _json_response('Invalid access token'),
        },
    },
    {
        'path': '/api/tokens/reset', 'method': 'post', 'tag': 'Tokens',
        'operation_id': 'tokens_reset', 'endpoint': tokens_module.reset,
        'body': 'PasswordResetRequest',
        'responses': {
            '204': _json_response('Password reset email sent', 'Empty'),
        },
    },
    {
        'path': '/api/tokens/reset', 'method': 'put', 'tag': 'Tokens',
        'operation_id': 'tokens_password_reset',
        'endpoint': tokens_module.password_reset, 'body': 'PasswordReset',
        'responses': {
            '204': _json_response('Password reset successful', 'Empty'),
            '400': _json_response('Invalid reset token'),
        },
    },
    {
        'path': '/api/me/following', 'method': 'get', 'tag': 'Users',
        'operation_id': 'users_my_following',
        'endpoint': users_module.my_following, 'security': _TOKEN_AUTH,
        'parameters': _STRING_PAGINATION,
        'responses': {'200': _json_response('OK', 'PaginatedUser')},
    },
    {
        'path': '/api/me/followers', 'method': 'get', 'tag': 'Users',
        'operation_id': 'users_my_followers',
        'endpoint': users_module.my_followers, 'security': _TOKEN_AUTH,
        'parameters': _STRING_PAGINATION,
        'responses': {'200': _json_response('OK', 'PaginatedUser')},
    },
    {
        'path': '/api/users/{id}', 'method': 'get', 'tag': 'Users',
        'operation_id': 'users_get', 'endpoint': users_module.get,
        'security': _TOKEN_AUTH, 'parameters': [_PATH_ID],
        'responses': {
            '200': _json_response('OK', 'User'),
            '404': _json_response('User not found'),
        },
    },
    {
        'path': '/api/posts/{id}', 'method': 'get', 'tag': 'Posts',
        'operation_id': 'posts_get', 'endpoint': posts_module.get,
        'security': _TOKEN_AUTH, 'parameters': [_PATH_ID],
        'responses': {
            '200': _json_response('OK', 'Post'),
            '404': _json_response('Post not found'),
        },
    },
    {
        'path': '/api/posts/{id}', 'method': 'put', 'tag': 'Posts',
        'operation_id': 'posts_put', 'endpoint': posts_module.put,
        'security': _TOKEN_AUTH, 'parameters': [_PATH_ID],
        'body': 'PostUpdate',
        'responses': {
            '200': _json_response('OK', 'Post'),
            '403': _json_response('Not allowed to edit this post'),
            '404': _json_response('Post not found'),
        },
    },
    {
        'path': '/api/posts/{id}', 'method': 'delete', 'tag': 'Posts',
        'operation_id': 'posts_delete', 'endpoint': posts_module.delete,
        'security': _TOKEN_AUTH, 'parameters': [_PATH_ID],
        'responses': {
            '204': _json_response('No Content'),
            '403': _json_response('Not allowed to delete the post'),
        },
    },
    {
        'path': '/api/users/{username}', 'method': 'get', 'tag': 'Users',
        'operation_id': 'users_get_by_username',
        'endpoint': users_module.get_by_username, 'security': _TOKEN_AUTH,
        'parameters': [_PATH_USERNAME],
        'responses': {
            '200': _json_response('OK', 'User'),
            '404': _json_response('User not found'),
        },
    },
    {
        'path': '/api/users/{id}/posts', 'method': 'get', 'tag': 'Posts',
        'operation_id': 'posts_user_all', 'endpoint': posts_module.user_all,
        'security': _TOKEN_AUTH,
        'parameters': [_PATH_ID] + _DATETIME_PAGINATION,
        'responses': {
            '200': _json_response('OK', 'PaginatedPost'),
            '404': _json_response('User not found'),
        },
    },
    {
        'path': '/api/me/following/{id}', 'method': 'get', 'tag': 'Users',
        'operation_id': 'users_is_followed',
        'endpoint': users_module.is_followed, 'security': _TOKEN_AUTH,
        'parameters': [_PATH_ID],
        'responses': {
            '204': _json_response('User is followed.', 'Empty'),
            '404': _json_response('User is not followed'),
        },
    },
    {
        'path': '/api/me/following/{id}', 'method': 'post', 'tag': 'Users',
        'operation_id': 'users_follow', 'endpoint': users_module.follow,
        'security': _TOKEN_AUTH, 'parameters': [_PATH_ID],
        'responses': {
            '204': _json_response('User followed successfully.', 'Empty'),
            '404': _json_response('User not found'),
            '409': _json_response('User already followed.'),
        },
    },
    {
        'path': '/api/me/following/{id}', 'method': 'delete', 'tag': 'Users',
        'operation_id': 'users_unfollow', 'endpoint': users_module.unfollow,
        'security': _TOKEN_AUTH, 'parameters': [_PATH_ID],
        'responses': {
            '204': _json_response('User unfollowed successfully.', 'Empty'),
            '404': _json_response('User not found'),
            '409': _json_response('User is not followed.'),
        },
    },
    {
        'path': '/api/tokens/oauth2/{provider}', 'method': 'get',
        'tag': 'Tokens', 'operation_id': 'tokens_oauth2_authorize',
        'endpoint': tokens_module.oauth2_authorize,
        'parameters': [_PATH_PROVIDER],
        'responses': {
            '302': _json_response(
                "Redirect to OAuth2 provider's authentication page", 'Empty'),
            '404': _json_response('Unknown OAuth2 provider'),
        },
    },
    {
        'path': '/api/tokens/oauth2/{provider}', 'method': 'post',
        'tag': 'Tokens', 'operation_id': 'tokens_oauth2_new',
        'endpoint': tokens_module.oauth2_new, 'body': 'OAuth2',
        'parameters': [_PATH_PROVIDER],
        'responses': {
            '200': _json_response('OK', 'Token'),
            '401': _json_response('Invalid code or state'),
            '404': _json_response('Unknown OAuth2 provider'),
        },
    },
    {
        'path': '/api/users/{id}/following', 'method': 'get', 'tag': 'Users',
        'operation_id': 'users_following', 'endpoint': users_module.following,
        'security': _TOKEN_AUTH,
        'parameters': [_PATH_ID] + _STRING_PAGINATION,
        'responses': {
            '200': _json_response('OK', 'PaginatedUser'),
            '404': _json_response('User not found'),
        },
    },
    {
        'path': '/api/users/{id}/followers', 'method': 'get', 'tag': 'Users',
        'operation_id': 'users_followers', 'endpoint': users_module.followers,
        'security': _TOKEN_AUTH,
        'parameters': [_PATH_ID] + _STRING_PAGINATION,
        'responses': {
            '200': _json_response('OK', 'PaginatedUser'),
            '404': _json_response('User not found'),
        },
    },
]


_USER_PROPERTIES = {
    'id': {'type': 'integer', 'readOnly': True},
    'url': {'type': 'string', 'readOnly': True},
    'username': {'type': 'string', 'minLength': 3, 'maxLength': 64},
    'email': {'type': 'string', 'maxLength': 120},
    'password': {'type': 'string', 'writeOnly': True, 'minLength': 3},
    'has_password': {'type': 'boolean', 'readOnly': True},
    'avatar_url': {'type': 'string', 'readOnly': True},
    'about_me': {'type': 'string', 'maxLength': 140, 'nullable': True},
    'first_seen': {'type': 'string', 'format': 'date-time',
                   'readOnly': True},
    'last_seen': {'type': 'string', 'format': 'date-time', 'readOnly': True},
    'posts_url': {'type': 'string', 'format': 'url', 'readOnly': True},
}

_POST_PROPERTIES = {
    'id': {'type': 'integer', 'readOnly': True},
    'url': {'type': 'string', 'readOnly': True},
    'text': {'type': 'string', 'minLength': 1, 'maxLength': 280},
    'timestamp': {'type': 'string', 'format': 'date-time', 'readOnly': True},
    'author': {'readOnly': True, 'allOf': [_ref('User')]},
}

_PAGINATION_PROPERTIES = {
    'limit': {'type': 'integer'},
    'offset': {'type': 'integer'},
    'count': {'type': 'integer', 'readOnly': True},
    'total': {'type': 'integer', 'readOnly': True},
}


def _pagination_schema(after_schema):
    properties = {
        'limit': _PAGINATION_PROPERTIES['limit'],
        'offset': _PAGINATION_PROPERTIES['offset'],
        'after': after_schema,
        'count': _PAGINATION_PROPERTIES['count'],
        'total': _PAGINATION_PROPERTIES['total'],
    }
    return {'type': 'object', 'properties': properties}


SCHEMAS = {
    'User': {
        'type': 'object',
        'properties': _USER_PROPERTIES,
        'required': ['email', 'password', 'username'],
    },
    'UpdateUserUpdate': {
        'type': 'object',
        'properties': dict(_USER_PROPERTIES, old_password={
            'type': 'string', 'writeOnly': True, 'minLength': 3}),
    },
    'DateTimePagination': _pagination_schema(
        {'type': 'string', 'format': 'date-time', 'writeOnly': True}),
    'Post': {
        'type': 'object',
        'properties': _POST_PROPERTIES,
        'required': ['text'],
    },
    'PaginatedPost': {
        'type': 'object',
        'properties': {
            'pagination': _ref('DateTimePagination'),
            'data': {'type': 'array', 'items': _ref('Post')},
        },
    },
    'StringPagination': _pagination_schema({'type': 'string',
                                            'writeOnly': True}),
    'PaginatedUser': {
        'type': 'object',
        'properties': {
            'pagination': _ref('StringPagination'),
            'data': {'type': 'array', 'items': _ref('User')},
        },
    },
    'Token': {
        'type': 'object',
        'properties': {
            'access_token': {'type': 'string'},
            'refresh_token': {'type': 'string'},
        },
        'required': ['access_token'],
    },
    'Empty': {'type': 'object', 'properties': {}},
    'PasswordResetRequest': {
        'type': 'object',
        'properties': {'email': {'type': 'string', 'maxLength': 120}},
        'required': ['email'],
    },
    'PasswordReset': {
        'type': 'object',
        'properties': {
            'token': {'type': 'string'},
            'new_password': {'type': 'string', 'minLength': 3},
        },
        'required': ['new_password', 'token'],
    },
    'PostUpdate': {'type': 'object', 'properties': _POST_PROPERTIES},
    'OAuth2': {
        'type': 'object',
        'properties': {
            'code': {'type': 'string'},
            'state': {'type': 'string'},
        },
        'required': ['code', 'state'],
    },
}

SECURITY_SCHEMES = {
    'basic_auth': {'type': 'http', 'scheme': 'basic'},
    'token_auth': {'type': 'http', 'scheme': 'bearer'},
}


def summary_and_description(endpoint):
    """Split the docstring of a route into a summary and a description, the
    way the original application did."""
    lines = [line.strip() for line in (endpoint.__doc__ or '').strip().split(
        '\n')]
    return lines[0], '\n'.join(lines[1:]).strip()


def apispec(server_url, description):
    """Build the OpenAPI document of the API."""
    paths = {}
    for operation in OPERATIONS:
        summary, operation_description = summary_and_description(
            operation['endpoint'])
        spec = {
            'operationId': operation['operation_id'],
            'parameters': list(operation.get('parameters', [])),
            'tags': [operation['tag']],
            'summary': summary,
        }
        if operation_description:
            spec['description'] = operation_description
        spec['responses'] = operation['responses']
        if 'body' in operation:
            spec['requestBody'] = _body(operation['body'])
        if 'security' in operation:
            spec['security'] = operation['security']
        paths.setdefault(operation['path'], {})[operation['method']] = spec

    return {
        'info': {
            'description': description,
            'title': settings.APIFAIRY_TITLE,
            'version': settings.APIFAIRY_VERSION,
        },
        'servers': [{'url': server_url}],
        'tags': [{'name': tag.title()} for tag in settings.APIFAIRY_TAGS],
        'paths': paths,
        'openapi': '3.0.3',
        'components': {
            'schemas': SCHEMAS,
            'securitySchemes': SECURITY_SCHEMES,
        },
    }
