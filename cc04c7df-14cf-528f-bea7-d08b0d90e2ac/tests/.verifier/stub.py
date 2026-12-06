"""Grader-owned stand-ins for the LARS GPU API and the Folding@Home stats API.

Behaviour follows State A's stubbed-folding-endpoints-war (StubbedLarsEndpoint,
StubbedPointsEndpoint, StubbedUnitsEndpoint) at 03b26502. The /__stub/ control surface is
grader-only: it switches a failure mode on or off and is never reachable from the agent.
"""

from __future__ import annotations

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

STATE_A = "/opt/grader/statea"  # grader-only copy of the handed-out tree, made at image build time
LARS_SOURCE = "stubbed-folding-endpoints-war/src/main/java/me/zodac/folding/test/stub/StubbedLarsEndpoint.java"
LARS_SHA256 = "f030d69bbb902fba0971fbd3dded8698d61e0e900bc5d993ff92591f5ce565f0"


def _lars_template() -> str:
    """The row template of State A's LARS stand-in: the string literals of LARS_GPU_TEMPLATE, joined."""
    import hashlib
    import re

    with open(f"{STATE_A}/{LARS_SOURCE}", encoding="utf-8") as source:
        java = source.read()
    start = java.index("LARS_GPU_TEMPLATE =")
    expression = java[start:java.index(";", start)]
    text = "".join(json.loads(f'"{literal}"') for literal in re.findall(r'"((?:[^"\\]|\\.)*)"', expression))
    if hashlib.sha256(text.encode("utf-8")).hexdigest() != LARS_SHA256:
        raise SystemExit("stub: the LARS row template of State A does not match its pinned digest")
    return text


LARS_TEMPLATE = _lars_template()

# State A's three stand-in resources; their JAX-RS annotations are the route table below.
ROUTE_SOURCES = tuple(f"stubbed-folding-endpoints-war/src/main/java/me/zodac/folding/test/stub/{name}.java"
                      for name in ("StubbedLarsEndpoint", "StubbedPointsEndpoint", "StubbedUnitsEndpoint"))
# sha256 of the derived table, canonical JSON of [[verb, path template, Java method], ...]
ROUTES_SHA256 = "cbcbeab062685cb73fc02c64cf762f31413492856467927435df25d50873e149"


def _routes() -> list[tuple[str, tuple[str, ...], str]]:
    """(verb, path template segments, Java method name) of every resource method of State A's stubs."""
    import hashlib
    import re

    verb_line = re.compile(r"^\s*@(GET|POST|PUT|DELETE|PATCH|HEAD|OPTIONS)\s*$")
    path_line = re.compile(r'^\s*@Path\("([^"]*)"\)\s*$')
    method_line = re.compile(r"^\s*public\s+Response\s+(\w+)\s*\(")
    table: list[list[str]] = []
    for rel in ROUTE_SOURCES:
        with open(f"{STATE_A}/{rel}", encoding="utf-8") as source:
            lines = source.read().splitlines()
        base, verb, sub = None, None, ""
        for line in lines:
            if (m := path_line.match(line)) and base is None:
                base = m.group(1)
            elif m:
                sub = m.group(1)
            elif m := verb_line.match(line):
                verb = m.group(1)
            elif (m := method_line.match(line)) and verb is not None:
                path = "/".join(part for part in f"{base or ''}/{sub}".split("/") if part)
                table.append([verb, f"/{path}", m.group(1)])
                verb, sub = None, ""
    canonical = json.dumps(table, separators=(",", ":"))
    if hashlib.sha256(canonical.encode("utf-8")).hexdigest() != ROUTES_SHA256:
        raise SystemExit("stub: the route table of State A's stand-ins does not match its pinned digest")
    return [(verb, tuple(path.split("/")[1:]), name) for verb, path, name in table]


ROUTES = _routes()


def _match(method: str, segments: list[str]) -> tuple[str, dict[str, str]] | None:
    """The Java method State A dispatches ``method`` on ``segments`` to, with its path parameters."""
    for verb, template, name in ROUTES:
        if verb != method or len(template) != len(segments):
            continue
        params: dict[str, str] = {}
        for want, got in zip(template, segments):
            if want.startswith("{") and want.endswith("}"):
                params[want[1:-1]] = got
            elif want != got:
                break
        else:
            return name, params
    return None

LOCK = threading.Lock()
STATE: dict[str, object] = {"points": {}, "units": {}, "gpus": {}, "fail": ""}


def _key(user: str, passkey: str | None) -> str:
    # Java string concatenation of a null passkey yields "null".
    return user + ("null" if passkey is None else passkey)


def _java_long(text: str | None) -> int:
    if text is None:
        return 0
    return int(text)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args: object) -> None:  # quiet
        return

    def _send(self, status: int, body: bytes = b"", ctype: str | None = None) -> None:
        self.send_response(status)
        if ctype:
            self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body and self.command != "HEAD":
            self.wfile.write(body)

    def _body(self) -> bytes:
        length = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(length) if length else b""

    def _route(self) -> None:
        parts = urlsplit(self.path)
        path = unquote(parts.path)
        query = {k: v[0] for k, v in parse_qs(parts.query, keep_blank_values=True).items()}
        method = self.command
        body = self._body()

        if path.startswith("/__stub/"):
            with LOCK:
                if path == "/__stub/fail":
                    STATE["fail"] = query.get("mode", "")
                elif path == "/__stub/reset":
                    STATE.update(points={}, units={}, gpus={}, fail="")
            self._send(200)
            return

        fail = STATE["fail"]
        if fail == "500":
            self._send(500, b"stub failure", "text/plain")
            return
        if fail == "garbage":
            self._send(200, b"<<not json>>", "application/json")
            return

        segments = [s for s in path.split("/") if s]
        with LOCK:
            route = _match(method, segments)
            if route is not None:
                name, params = route
                RESOURCE_METHODS[name](self, params, query, body)
                return
        self._send(404)

    do_GET = do_POST = do_DELETE = do_PUT = do_PATCH = do_HEAD = _route


# State A's resource methods, by Java method name; each runs under LOCK.
def _points() -> dict[str, int]:
    return STATE["points"]  # type: ignore[return-value]


def _units() -> dict[str, int]:
    return STATE["units"]  # type: ignore[return-value]


def _gpus() -> dict[str, dict]:
    return STATE["gpus"]  # type: ignore[return-value]


def get_user_points(h: Handler, params: dict[str, str], query: dict[str, str], body: bytes) -> None:
    key = _key(params["foldingUserName"], query.get("passkey"))
    h._send(200, json.dumps({"earned": _points().get(key, 0)}, separators=(",", ":")).encode(), "application/json")


def update_user_points(h: Handler, params: dict[str, str], query: dict[str, str], body: bytes) -> None:
    points = _points()
    key = _key(params["foldingUserName"], query.get("passkey"))
    value = _java_long(query.get("points"))
    points[key] = value if value == 0 else points.get(key, 0) + value
    h._send(200)


def delete_user_points(h: Handler, params: dict[str, str], query: dict[str, str], body: bytes) -> None:
    _points().clear()
    h._send(200)


def get_user_units(h: Handler, params: dict[str, str], query: dict[str, str], body: bytes) -> None:
    units = _units()
    key = _key(query.get("user", "null"), query.get("passkey"))
    rows = [{"finished": units[key]}] if key in units else []
    h._send(200, json.dumps(rows, separators=(",", ":")).encode(), "application/json")


def update_user_units(h: Handler, params: dict[str, str], query: dict[str, str], body: bytes) -> None:
    units = _units()
    key = _key(query.get("user", "null"), query.get("passkey"))
    value = int(query.get("units") or 0)
    units[key] = value if value == 0 else units.get(key, 0) + value
    h._send(200)


def delete_user_units(h: Handler, params: dict[str, str], query: dict[str, str], body: bytes) -> None:
    _units().clear()
    h._send(200)


def add_gpus(h: Handler, params: dict[str, str], query: dict[str, str], body: bytes) -> None:
    gpus = _gpus()
    for gpu in json.loads(body or b"[]"):
        gpus[gpu["modelInfo"]] = gpu
    h._send(201)


def delete_gpus(h: Handler, params: dict[str, str], query: dict[str, str], body: bytes) -> None:
    _gpus().clear()
    h._send(200)


def get_gpus(h: Handler, params: dict[str, str], query: dict[str, str], body: bytes) -> None:
    page = ['<html><table id="primary-datatable"<tbody>']
    for gpu in _gpus().values():
        row = LARS_TEMPLATE
        for field in ("displayName", "manufacturer", "modelInfo", "rank", "averagePpd"):
            row = row.replace("${" + field + "}", str(gpu.get(field, "")))
        page.append(row)
    page.append("</tbody></table></html>")
    h._send(200, "".join(page).encode(), "text/plain")


RESOURCE_METHODS = {
    "getUserPoints": get_user_points, "updateUserPoints": update_user_points, "deleteUserPoints": delete_user_points,
    "getUserUnits": get_user_units, "updateUserUnits": update_user_units, "deleteUserUnits": delete_user_units,
    "addGpus": add_gpus, "deleteGpus": delete_gpus, "getGpus": get_gpus,
}
if sorted(RESOURCE_METHODS) != sorted(name for _, _, name in ROUTES):
    raise SystemExit("stub: State A's stand-ins name resource methods this stub does not implement")


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8082
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.serve_forever()


if __name__ == "__main__":
    main()
