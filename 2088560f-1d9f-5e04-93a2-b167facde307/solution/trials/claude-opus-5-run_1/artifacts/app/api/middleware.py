"""The middleware of the application."""

from starlette.datastructures import Headers, MutableHeaders
from starlette.middleware.cors import CORSMiddleware as StarletteCORS
from starlette.responses import Response
from starlette.routing import compile_path

# The methods that the original application allowed in cross-origin
# requests.
CORS_METHODS = ['DELETE', 'GET', 'HEAD', 'OPTIONS', 'PATCH', 'POST', 'PUT']

METHOD_ORDER = ['OPTIONS', 'GET', 'HEAD', 'POST', 'PUT', 'PATCH', 'DELETE']


def route_table(app, routers):
    """The paths of the application, with the methods each one accepts."""
    table = []
    for prefix, router in routers:
        for route in router.routes:
            table.append((compile_path(prefix + route.path)[0],
                          set(route.methods or [])))
    for route in app.routes:
        regex = getattr(route, 'path_regex', None)
        if regex is not None:
            table.append((regex, set(getattr(route, 'methods', None) or [])))
    return table


def allowed_methods(table, path):
    """The methods that the application accepts for a path, or ``None`` if
    the path is not one of the application's."""
    methods = set()
    for regex, route_methods in table:
        if regex.match(path):
            methods.update(route_methods)
    if not methods:
        return None
    methods.add('OPTIONS')
    return [method for method in METHOD_ORDER if method in methods]


class OptionsMiddleware:
    """Answer OPTIONS requests with the methods a route accepts, as the
    original application did."""

    def __init__(self, app, routes):
        self.app = app
        self.routes = routes

    async def __call__(self, scope, receive, send):
        if scope['type'] == 'http' and scope['method'] == 'OPTIONS':
            methods = allowed_methods(self.routes, scope['path'])
            if methods is not None:
                response = Response(
                    content=b'', status_code=200,
                    headers={'Allow': ', '.join(methods)},
                    media_type='text/html; charset=utf-8')
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)


class CORSMiddleware(StarletteCORS):
    """FastAPI's CORS middleware, configured and adjusted to answer the way
    the original application answered.

    The original let the application itself answer preflight requests and
    only added the cross-origin headers to the response, so this subclass
    does not answer preflight requests on its own. It also leaves the
    requests that carry no ``Origin`` header untouched.
    """

    def __init__(self, app):
        super().__init__(app, allow_origin_regex='.*', allow_credentials=True,
                         allow_methods=CORS_METHODS, allow_headers=['*'])
        # the original did not set a lifetime for the preflight response
        self.preflight_headers.pop('Access-Control-Max-Age', None)

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http' or 'origin' not in Headers(scope=scope):
            await self.app(scope, receive, send)
            return
        await self.simple_response(scope, receive, send,
                                   request_headers=Headers(scope=scope))

    async def simple_response(self, scope, receive, send, request_headers):
        if scope['method'] == 'OPTIONS':
            async def send_preflight(message):
                if message['type'] == 'http.response.start':
                    self.add_preflight_headers(MutableHeaders(scope=message),
                                               request_headers)
                await send(message)

            await super().simple_response(scope, receive, send_preflight,
                                          request_headers=request_headers)
        else:
            await super().simple_response(scope, receive, send,
                                          request_headers=request_headers)

    def add_preflight_headers(self, headers, request_headers):
        """Add the headers that answer a preflight request, which the
        original added only when the requested method was allowed."""
        allow_methods = self.preflight_headers['Access-Control-Allow-Methods']
        requested_method = request_headers.get(
            'access-control-request-method', '').upper()
        if not requested_method or requested_method not in allow_methods:
            return
        headers['Access-Control-Allow-Methods'] = allow_methods
        requested_headers = request_headers.get(
            'access-control-request-headers')
        if requested_headers:
            headers['Access-Control-Allow-Headers'] = ', '.join(sorted(
                {header.strip().lower()
                 for header in requested_headers.split(',')}))

    @staticmethod
    def allow_explicit_origin(headers, origin):
        # as in the base class, with the order in which the original listed
        # the values of the Vary header
        headers['Access-Control-Allow-Origin'] = origin
        headers['Vary'] = ', '.join(['Origin', *headers.getlist('Vary')])
