"""Replay-log ingest endpoint.

POST /api/v1/client/replay/ingest

Accepts an archive of JSONL replay logs and re-applies the recorded
requests against the running application (via an in-process proxy through
an ASGI test client). See ``docs/plans/request_replay.md`` for the full
design.

Supported archive formats: ``tar.zst`` (the canonical CLI output),
``tar.gz``/``tgz``, plain ``tar``, and ``zip``. Format is detected from
magic bytes in the request body; the ``Content-Type`` header is only
used to reject obvious mismatches at the door.
"""
from __future__ import annotations

from fastapi import APIRouter, Query, Request
from starlette.concurrency import run_in_threadpool
from starlette.responses import Response

from argus.backend.error_handlers import APIException
from argus.backend.service.replay_service import ReplayService
from argus.backend.service.user import api_login_required
from argus.backend.util.encoders import ArgusJSONResponse

bp = APIRouter(prefix="/replay")


ACCEPTED_CONTENT_TYPES = frozenset({
    # tar.zst -- canonical CLI output
    "application/x-tar-zstd",
    "application/zstd",
    # tar.gz / .tgz / raw .gz
    "application/gzip",
    "application/x-gzip",
    "application/x-tar-gzip",
    "application/x-tgz",
    # plain tar
    "application/x-tar",
    "application/tar",
    # zip
    "application/zip",
    "application/x-zip-compressed",
    "application/x-zip",
    # generic binary upload (curl default)
    "application/octet-stream",
})

_TRUTHY = {"1", "true", "yes"}


class UnsupportedMediaType(APIException):
    """Request body is not one of :data:`ACCEPTED_CONTENT_TYPES`."""


class EmptyRequest(APIException):
    """Request body is empty -- nothing to ingest."""


@bp.post("/ingest", name="api.client_api.replay_api.replay_ingest",
         dependencies=[api_login_required()])
async def replay_ingest(
    request: Request,
    dry_run: str = Query("false"),
    create_missing_tests: str = Query("false"),
    backfill_logs: str = Query("true"),
) -> Response:
    content_type = (request.headers.get("content-type") or "").split(";", 1)[0].strip().lower()
    if content_type and content_type not in ACCEPTED_CONTENT_TYPES:
        raise UnsupportedMediaType(
            f"expected one of {sorted(ACCEPTED_CONTENT_TYPES)}, got {content_type!r}"
        )

    archive = await request.body()
    if not archive:
        raise EmptyRequest("request body is empty")

    # Propagate the caller's Authorization header to the in-process test
    # client so internal proxied requests inherit the same identity the
    # controllers would otherwise reject.
    auth_header = request.headers.get("Authorization")

    # ``ReplayServiceError`` inherits from ``APIException`` and is answered
    # with the shared API error envelope.
    service = ReplayService(
        app=request.app,
        auth_header=auth_header,
        create_missing_tests=create_missing_tests.lower() in _TRUTHY,
        backfill_logs=backfill_logs.lower() in _TRUTHY,
    )
    # The ingest drives the application against itself and blocks while it
    # does, so it is kept off the event loop.
    summary = await run_in_threadpool(service.ingest, archive, dry_run=dry_run.lower() in _TRUTHY)

    return ArgusJSONResponse({"status": "ok", "response": summary.as_dict()})
