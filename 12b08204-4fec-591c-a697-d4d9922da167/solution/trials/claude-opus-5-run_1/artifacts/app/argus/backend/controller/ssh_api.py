import logging
from dataclasses import asdict
from typing import TypedDict

from fastapi import APIRouter, Body, Query
from starlette.responses import Response

from argus.backend.context import get_current_user
from argus.backend.models.web import UserRoles
from argus.backend.routing import READ_METHODS
from argus.backend.service.tunnel_service import TunnelService, TunnelServiceException
from argus.backend.service.user import allow_ssh_tunnel_server_scope, api_login_required, check_roles
from argus.backend.util.encoders import ArgusJSONResponse


class RegisterTunnelPayload(TypedDict, total=False):
    public_key: str
    ttl_seconds: int


bp = APIRouter(prefix="/ssh")

LOGGER = logging.getLogger(__name__)


@bp.post("/tunnel", name="api.client_api.ssh_api.register_tunnel",
         dependencies=[api_login_required()])
def register_tunnel(payload: dict = Body(...)) -> Response:
    """
    Register a client SSH public key and obtain proxy tunnel connection details.

    Request JSON body
    -----------------
    public_key  : str  — OpenSSH-format ed25519 (or other) public key (required)
    ttl_seconds : int  — optional key lifetime in seconds.
                         Must be within [3600, 2592000] (1h..30d).
                         Default is 86400 (24h).

    Response
    --------
    {
        "status": "ok",
        "response": {
            "key_id":               "<uuid>",
            "proxy_host":           "proxy.example.com",
            "proxy_port":           22,
            "proxy_user":           "argus-proxy",
            "target_host":          "10.0.0.5",
            "target_port":          8080,
            "host_key_fingerprint": "SHA256:...",
            "expires_at":           "2026-04-16T12:00:00Z"
        }
    }
    """
    result = TunnelService().register_tunnel(
        user=get_current_user(),
        public_key=payload.get("public_key"),
        ttl_seconds=payload.get("ttl_seconds"),
    )
    return ArgusJSONResponse({"status": "ok", "response": asdict(result)})


@bp.api_route("/tunnel", methods=READ_METHODS, name="api.client_api.ssh_api.get_tunnel_connection",
              dependencies=[api_login_required()])
def get_tunnel_connection(proxy_host: str | None = Query(None)) -> Response:
    result = TunnelService().get_tunnel_connection(
        user_id=get_current_user().id,
        proxy_host=proxy_host,
    )
    return ArgusJSONResponse({"status": "ok", "response": asdict(result)})


@bp.api_route("/tunnel/keys", methods=READ_METHODS, name="api.client_api.ssh_api.get_user_keys",
              dependencies=[api_login_required()])
def get_user_keys(tunnel_id: str | None = Query(None)) -> Response:
    """
    Return SSH keys owned by the authenticated user.

    Optional query params:
    - tunnel_id: UUID of a specific tunnel to scope keys
    """
    result = TunnelService().list_keys(tunnel_id=tunnel_id, user_id=get_current_user().id)
    return ArgusJSONResponse({"status": "ok", "response": [asdict(row) for row in result]})


@bp.api_route("/keys", methods=READ_METHODS, name="api.client_api.ssh_api.get_authorized_keys",
              dependencies=[api_login_required(), check_roles([UserRoles.SSHTunnelServer, UserRoles.Admin])])
@allow_ssh_tunnel_server_scope
def get_authorized_keys(fingerprint: str | None = Query(None)) -> Response:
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
        keys_text = TunnelService().get_authorized_keys(fingerprint=fingerprint)
    except TunnelServiceException as exc:
        # Answer in plain text. The shared JSON error handler replies 200, and
        # sshd would then read the JSON body as an authorized_keys file.
        LOGGER.warning("Rejected authorized_keys request: %s", exc)
        return Response("", media_type="text/plain", status_code=400)
    except Exception:  # noqa: BLE001
        # Same reason. A driver error, a timeout, or a missing secondary index
        # must not reach sshd as a 200 with a JSON body.
        LOGGER.exception("authorized_keys lookup failed")
        return Response("", media_type="text/plain", status_code=500)
    return Response(keys_text, media_type="text/plain")
