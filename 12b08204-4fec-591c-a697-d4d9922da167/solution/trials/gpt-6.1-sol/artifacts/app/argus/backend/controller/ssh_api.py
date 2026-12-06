from pydantic import BaseModel, ConfigDict
from argus.backend.http import validate_json_content
from fastapi import APIRouter, Request, Query, Body, Depends
from starlette.responses import Response
from argus.backend.util.config import Config
from argus.backend.http import require_login, require_roles
import logging
import logging
from dataclasses import asdict
from typing import TypedDict
from argus.backend.error_handlers import handle_api_exception
from argus.backend.models.web import UserRoles
from argus.backend.service.tunnel_service import TunnelService, TunnelServiceException

class RegisterTunnelPayload(TypedDict, total=False):
    public_key: str
    ttl_seconds: int
from argus.backend.http import ArgusRoute
bp = APIRouter(route_class=ArgusRoute, prefix='/ssh')
LOGGER = logging.getLogger(__name__)

@bp.api_route('/tunnel', methods=['POST'], name='api.client_api.ssh_api.register_tunnel', dependencies=[Depends(require_login)], response_model=None)
def register_tunnel(request: Request, *, body_data: object=Body(...)):
    validate_json_content(request)
    '\n    Register a client SSH public key and obtain proxy tunnel connection details.\n\n    Request JSON body\n    -----------------\n    public_key  : str  — OpenSSH-format ed25519 (or other) public key (required)\n    ttl_seconds : int  — optional key lifetime in seconds.\n                         Must be within [3600, 2592000] (1h..30d).\n                         Default is 86400 (24h).\n\n    Response\n    --------\n    {\n        "status": "ok",\n        "response": {\n            "key_id":               "<uuid>",\n            "proxy_host":           "proxy.example.com",\n            "proxy_port":           22,\n            "proxy_user":           "argus-proxy",\n            "target_host":          "10.0.0.5",\n            "target_port":          8080,\n            "host_key_fingerprint": "SHA256:...",\n            "expires_at":           "2026-04-16T12:00:00Z"\n        }\n    }\n    '
    payload: RegisterTunnelPayload = body_data or {}
    public_key = payload.get('public_key')
    ttl_seconds = payload.get('ttl_seconds')
    result = TunnelService().register_tunnel(user=request.state.user, public_key=public_key, ttl_seconds=ttl_seconds, request=request)
    return {'status': 'ok', 'response': asdict(result)}

@bp.api_route('/tunnel', methods=['GET', 'HEAD'], name='api.client_api.ssh_api.get_tunnel_connection', dependencies=[Depends(require_login)], response_model=None)
def get_tunnel_connection(request: Request, *, query_proxy_host: str | None=Query(None, alias='proxy_host')):
    result = TunnelService().get_tunnel_connection(user_id=request.state.user.id, proxy_host=query_proxy_host, request=request)
    return {'status': 'ok', 'response': asdict(result)}

@bp.api_route('/tunnel/keys', methods=['GET', 'HEAD'], name='api.client_api.ssh_api.get_user_keys', dependencies=[Depends(require_login)], response_model=None)
def get_user_keys(request: Request, *, query_tunnel_id: str | None=Query(None, alias='tunnel_id')):
    """
    Return SSH keys owned by the authenticated user.

    Optional query params:
    - tunnel_id: UUID of a specific tunnel to scope keys
    """
    tunnel_id = query_tunnel_id
    result = TunnelService().list_keys(tunnel_id=tunnel_id, user_id=request.state.user.id)
    return {'status': 'ok', 'response': [asdict(row) for row in result]}

@bp.api_route('/keys', methods=['GET', 'HEAD'], name='api.client_api.ssh_api.get_authorized_keys', dependencies=[Depends(require_login), Depends(require_roles([UserRoles.SSHTunnelServer, UserRoles.Admin], api=False))], response_model=None, openapi_extra={'ssh_tunnel_scope': True})
def get_authorized_keys(request: Request, *, query_fingerprint: str | None=Query(None, alias='fingerprint')):
    """
    Return non-expired SSH public keys in OpenSSH ``authorized_keys`` format
    (plain text, one key per line).

    This endpoint is called by the proxy host's ``AuthorizedKeysCommand``
    (via ``argus ssh keys list``) on every SSH connection attempt.

    Optional query params:
    - fingerprint: ``SHA256:...`` of the key the client offered, taken from the
      sshd ``%f`` token. Scopes the response to that one key. Proxy hosts that
      still run the old wrapper omit it and get the full list.
    """
    try:
        keys_text = TunnelService().get_authorized_keys(fingerprint=query_fingerprint)
    except TunnelServiceException as exc:
        LOGGER.warning('Rejected authorized_keys request: %s', exc)
        return Response('', media_type='text/plain', status_code=400)
    except Exception:
        LOGGER.exception('authorized_keys lookup failed')
        return Response('', media_type='text/plain', status_code=500)
    return Response(keys_text, media_type='text/plain')
bp.routes.sort(key=lambda r: ('{path:path}' in getattr(r, 'path', ''), sum((1 for c in getattr(r, 'path', '') if c == '{')), -len(getattr(r, 'path', ''))))
