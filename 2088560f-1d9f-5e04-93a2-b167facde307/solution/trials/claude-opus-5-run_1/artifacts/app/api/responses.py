"""Response classes used throughout the API."""

import json

from starlette.responses import JSONResponse, Response


class APIJSONResponse(JSONResponse):
    """A JSON response rendered the way the original application rendered
    it: keys sorted, no whitespace between tokens and a final newline."""

    def render(self, content) -> bytes:
        return json.dumps(
            content,
            ensure_ascii=True,
            allow_nan=False,
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8') + b'\n'


class EmptyResponse(Response):
    """An empty response, as returned by the endpoints that answer with a
    204 status code."""

    def __init__(self, status_code=204, headers=None,
                 media_type='application/json'):
        super().__init__(content=b'', status_code=status_code,
                         headers=headers, media_type=media_type)
