"""FastAPI router for RomM Arena endpoints (/api/arena/*)."""

import time
from typing import Any

from arena import ARENA_VERSION
from arena.link_preview import get_link_preview
from arena.presence import PresenceHeartbeatPayload, update_presence
from arena.rankings_service import get_rankings
from arena.settings_service import (
    ArenaConfigResponse,
    ArenaSettingsUpdate,
    delete_arena_logo,
    get_arena_config,
    get_arena_logo_path,
    save_arena_logo,
    update_arena_settings,
)
from arena.status_service import (
    get_lobby_avatar,
    get_status_payload,
    list_open_netplay_rooms,
)
from fastapi import APIRouter, File, HTTPException, Path, Request, UploadFile, status
from fastapi.responses import FileResponse, HTMLResponse

from decorators.auth import protected_route
from handler.auth.constants import Scope
from handler.auth.dependencies import can_access, get_permissions
from handler.filesystem.assets_handler import build_asset_file_response
from models.permission import PermAction, PermEntity
from utils import get_version

router = APIRouter(prefix="/arena", tags=["arena"])


def _is_signed_in(request: Request) -> bool:
    """A real signed-in player: the kiosk guest is an anonymous visitor."""
    return bool(getattr(request.user, "is_authenticated", False)) and not getattr(
        request.user, "is_kiosk_guest", False
    )


def _require_status_access(request: Request) -> None:
    config = get_arena_config()
    if config.public_status_enabled:
        return
    if not _is_signed_in(request):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Public status dashboard is disabled.",
        )


@router.get("/health")
async def arena_health() -> dict[str, str]:
    """Return health and version metadata for the RomM Arena extension layer."""
    return {
        "status": "ok",
        "module": "romm-arena",
        "arena_version": ARENA_VERSION,
        "upstream_version": get_version(),
    }


@router.get("/config", response_model=ArenaConfigResponse)
def arena_config() -> ArenaConfigResponse:
    """Return public branding, theme, and feature flags for RomM Arena."""
    return get_arena_config()


@protected_route(
    router.patch,
    "/settings",
    scopes=[Scope.USERS_WRITE],
    response_model=ArenaConfigResponse,
)
def arena_update_settings(
    request: Request,
    payload: ArenaSettingsUpdate,
) -> ArenaConfigResponse:
    """Update RomM Arena branding and theme settings (admin only)."""
    return update_arena_settings(payload)


@protected_route(
    router.post,
    "/logo",
    scopes=[Scope.USERS_WRITE],
    response_model=ArenaConfigResponse,
)
async def arena_upload_logo(
    request: Request,
    file: UploadFile = File(...),
) -> ArenaConfigResponse:
    """Upload a custom instance logo (admin only)."""
    return await save_arena_logo(file)


@protected_route(
    router.delete,
    "/logo",
    scopes=[Scope.USERS_WRITE],
    response_model=ArenaConfigResponse,
)
def arena_delete_logo(request: Request) -> ArenaConfigResponse:
    """Remove the custom instance logo (admin only)."""
    return delete_arena_logo()


@router.get("/meta", response_class=HTMLResponse)
def arena_link_preview(request: Request) -> HTMLResponse:
    """Return the link-preview meta tags that nginx includes into index.html."""
    return HTMLResponse(
        get_link_preview(request), headers={"Cache-Control": "no-cache"}
    )


@router.get("/logo")
def arena_get_logo() -> FileResponse:
    """Serve the uploaded custom instance logo."""
    logo_path = get_arena_logo_path()
    if logo_path is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No custom logo configured.",
        )
    return FileResponse(
        path=logo_path,
        headers={"Cache-Control": "public, max-age=86400"},
    )


@router.post("/presence", status_code=status.HTTP_204_NO_CONTENT)
async def arena_presence(
    request: Request,
    payload: PresenceHeartbeatPayload,
) -> None:
    """Record or clear real-time presence for the authenticated user's tab."""
    if not getattr(request.user, "is_authenticated", False) or getattr(
        request.user, "is_kiosk_guest", False
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    await update_presence(
        user_id=int(request.user.id),
        username=str(request.user.username),
        avatar_path=str(getattr(request.user, "avatar_path", "") or ""),
        payload=payload,
    )


@router.get("/status")
async def arena_status(request: Request) -> dict[str, Any]:
    """Return live status dashboard payload (public if enabled in Arena settings)."""
    _require_status_access(request)
    return await get_status_payload(signed_in=_is_signed_in(request))


@router.get(
    "/avatars/{user_id}",
    responses={
        status.HTTP_401_UNAUTHORIZED: {
            "description": "The Lobby is closed to visitors and the caller is one."
        },
        status.HTTP_404_NOT_FOUND: {
            "description": "No avatar, or a visitor asked for someone the Lobby doesn't list."
        },
    },
)
async def arena_avatar(
    request: Request,
    user_id: int = Path(description="The ID of the user.", ge=1),
) -> FileResponse:
    """Serve a player's avatar to the Lobby, open to visitors when the Lobby is."""
    _require_status_access(request)
    path = await get_lobby_avatar(user_id, signed_in=_is_signed_in(request))
    if path is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Avatar not found"
        )
    return build_asset_file_response(path)


@router.get("/rankings")
async def arena_rankings(request: Request) -> dict[str, Any]:
    """Return Daily, Weekly, and Monthly activity rankings."""
    _require_status_access(request)
    username: str | None = None
    if getattr(request.user, "is_authenticated", False) and not getattr(
        request.user, "is_kiosk_guest", False
    ):
        username = str(request.user.username)
    return get_rankings(username=username)


@router.get("/netplay/rooms")
async def arena_netplay_rooms(request: Request) -> dict[str, Any]:
    """List open Netplay rooms across every game the authenticated user can see."""
    if not getattr(request.user, "is_authenticated", False) or getattr(
        request.user, "is_kiosk_guest", False
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    perms = get_permissions(request)
    if not can_access(perms, PermEntity.EMULATION, PermAction.READ):
        return {"rooms": [], "ts": int(time.time())}
    return await list_open_netplay_rooms(perms.can_see_rom)
