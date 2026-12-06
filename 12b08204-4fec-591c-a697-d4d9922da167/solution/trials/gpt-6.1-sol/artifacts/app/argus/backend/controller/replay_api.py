from __future__ import annotations
from pydantic import BaseModel, ConfigDict
'Replay-log ingest endpoint.\n\nPOST /api/v1/client/replay/ingest\n\nAccepts an archive of JSONL replay logs and re-applies the recorded\nrequests against the running ASGI app (via an in-process proxy through\nStarlette TestClient). See ``docs/plans/request_replay.md`` for\nthe full design.\n\nSupported archive formats: ``tar.zst`` (the canonical CLI output),\n``tar.gz``/``tgz``, plain ``tar``, and ``zip``. Format is detected from\nmagic bytes in the request body; the ``Content-Type`` header is only\nused to reject obvious mismatches at the door.\n'
from fastapi import APIRouter, Request, Query, Depends
from argus.backend.util.config import Config
from argus.backend.http import require_login
import logging
from argus.backend.error_handlers import APIException, handle_api_exception
from argus.backend.service.replay_service import ReplayService
from argus.backend.http import ArgusRoute
bp = APIRouter(route_class=ArgusRoute, prefix='/replay')
ACCEPTED_CONTENT_TYPES = frozenset({'application/x-tar-zstd', 'application/zstd', 'application/gzip', 'application/x-gzip', 'application/x-tar-gzip', 'application/x-tgz', 'application/x-tar', 'application/tar', 'application/zip', 'application/x-zip-compressed', 'application/x-zip', 'application/octet-stream'})

class UnsupportedMediaType(APIException):
    """Request body is not one of :data:`ACCEPTED_CONTENT_TYPES`."""

class EmptyRequest(APIException):
    """Request body is empty -- nothing to ingest."""

@bp.api_route('/ingest', methods=['POST'], name='api.client_api.replay_api.replay_ingest', dependencies=[Depends(require_login)], response_model=None)
def replay_ingest(request: Request, *, query_dry_run: str | None=Query('false', alias='dry_run'), query_create_missing_tests: str | None=Query('false', alias='create_missing_tests'), query_backfill_logs: str | None=Query('true', alias='backfill_logs')):
    content_type = (request.headers.get('content-type') or '').split(';', 1)[0].strip().lower()
    if content_type and content_type not in ACCEPTED_CONTENT_TYPES:
        raise UnsupportedMediaType(f'expected one of {sorted(ACCEPTED_CONTENT_TYPES)}, got {content_type!r}')
    archive = request.state.body
    if not archive:
        raise EmptyRequest('request body is empty')
    dry_run = query_dry_run.lower() in {'1', 'true', 'yes'}
    create_missing_tests = query_create_missing_tests.lower() in {'1', 'true', 'yes'}
    backfill_logs = query_backfill_logs.lower() in {'1', 'true', 'yes'}
    auth_header = request.headers.get('Authorization')
    summary = ReplayService(app=request.app, auth_header=auth_header, create_missing_tests=create_missing_tests, backfill_logs=backfill_logs).ingest(archive, dry_run=dry_run)
    return {'status': 'ok', 'response': summary.as_dict()}
bp.routes.sort(key=lambda r: ('{path:path}' in getattr(r, 'path', ''), sum((1 for c in getattr(r, 'path', '') if c == '{')), -len(getattr(r, 'path', ''))))
