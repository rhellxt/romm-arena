"""Client Token & Bearer authentication helper for Netplay Socket.IO handshakes.

Allows native clients such as RomP Netplay (`rompnet`) to authenticate on
`/netplay/socket.io` using a RomM Client Token (`rmm_...`) passed either in
the HTTP `Authorization: Bearer <token>` header or in the Socket.IO v5
connect `auth.token` payload, without needing a browser session cookie.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from fastapi import HTTPException

from handler.auth.base_handler import oauth_handler
from handler.auth.constants import CLIENT_TOKEN_PREFIX
from handler.auth.hybrid_auth import resolve_client_token
from handler.database import db_client_token_handler, db_device_handler
from handler.database.client_tokens_handler import LAST_USED_DEBOUNCE
from utils.datetime import older_than

if TYPE_CHECKING:
    from models.user import User


def _extract_bearer_token(environ: dict[str, Any], auth: Any) -> str | None:
    if isinstance(auth, dict):
        raw = auth.get("token")
        if isinstance(raw, str) and raw.strip():
            token = raw.strip()
            if token.lower().startswith("bearer "):
                token = token[7:].strip()
            if token:
                return token

    header_value: str | None = None
    http_auth = environ.get("HTTP_AUTHORIZATION")
    if isinstance(http_auth, str) and http_auth.strip():
        header_value = http_auth.strip()
    else:
        asgi_scope = environ.get("asgi.scope")
        if isinstance(asgi_scope, dict):
            for key, val in asgi_scope.get("headers") or ():
                if isinstance(key, bytes) and key.lower() == b"authorization":
                    header_value = val.decode("latin-1", errors="ignore").strip()
                    break

    if not header_value:
        return None
    parts = header_value.split(None, 1)
    if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip():
        return parts[1].strip()
    return None


async def authenticate_netplay_bearer(
    environ: dict[str, Any], auth: Any = None
) -> tuple[User, list[str]] | None:
    """Resolve a Client Token or OAuth JWT from a Socket.IO connect handshake."""
    token = _extract_bearer_token(environ, auth)
    if not token:
        return None

    if token.startswith(CLIENT_TOKEN_PREFIX):
        identity = resolve_client_token(token)
        if identity is None:
            return None

        client_token, user, effective_scopes = identity
        if older_than(client_token.last_used_at, LAST_USED_DEBOUNCE):
            db_client_token_handler.update_last_used(client_token.id)
            if client_token.device_id:
                db_device_handler.update_last_seen_debounced(client_token.device_id)
        user.set_last_active()
        return user, effective_scopes

    try:
        bearer_user, claims = (
            await oauth_handler.get_current_active_user_from_bearer_token(token)
        )
    except HTTPException:
        return None

    if bearer_user is None or claims is None or claims.get("type") != "access":
        return None

    token_scopes = set(str(claims.get("scopes", "")).split())
    overlapping = list(token_scopes & set(bearer_user.oauth_scopes))
    bearer_user.set_last_active()
    return bearer_user, overlapping
