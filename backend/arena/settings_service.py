"""Settings and branding storage for RomM Arena."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Final

from arena import ARENA_VERSION
from arena.db import arena_settings_table, ensure_arena_tables
from fastapi import HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from config import RESOURCES_BASE_PATH
from config.config_manager import config_manager as cm
from handler.database.base_handler import sync_session

AVAILABLE_THEMES: Final[tuple[str, ...]] = ("neon", "default")
MAX_LOGO_BYTES: Final[int] = 2 * 1024 * 1024
MAX_TITLE_LENGTH: Final[int] = 80
MAX_SUBTITLE_LENGTH: Final[int] = 160
MAX_GUIDE_TEXT_LENGTH: Final[int] = 2000
RECENT_GAMES_COUNTS: Final[tuple[int, ...]] = (7, 14, 21, 28)
DEFAULT_RECENT_GAMES_COUNT: Final[int] = 28

ALLOWED_LOGO_TYPES: Final[dict[str, str]] = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
    "image/svg+xml": ".svg",
    "image/x-icon": ".ico",
    "image/vnd.microsoft.icon": ".ico",
}

DEFAULT_SETTINGS: Final[dict[str, str]] = {
    "instance_title": "RomM Arena",
    "instance_subtitle": "",
    "theme": "neon",
    "public_status_enabled": "true",
    "public_recent_games_enabled": "true",
    "recent_games_count": str(DEFAULT_RECENT_GAMES_COUNT),
    "guide_enabled": "true",
    "guide_streaming_enabled": "true",
    "guide_streaming_ondemand_enabled": "false",
    "guide_custom_intro": "",
    "guide_custom_streaming_note": "",
    "logo_filename": "",
    "logo_version": "",
}


class ArenaConfigResponse(BaseModel):
    instance_title: str
    instance_subtitle: str
    theme: str
    available_themes: list[str]
    public_status_enabled: bool
    public_recent_games_enabled: bool
    recent_games_count: int
    guide_enabled: bool
    guide_streaming_enabled: bool
    guide_streaming_ondemand_enabled: bool
    guide_custom_intro: str
    guide_custom_streaming_note: str
    streaming_configured: bool
    streaming_multi_node: bool
    logo_url: str | None
    arena_version: str


class ArenaSettingsUpdate(BaseModel):
    instance_title: str | None = Field(default=None, max_length=MAX_TITLE_LENGTH)
    instance_subtitle: str | None = Field(default=None, max_length=MAX_SUBTITLE_LENGTH)
    theme: str | None = None
    public_status_enabled: bool | None = None
    public_recent_games_enabled: bool | None = None
    recent_games_count: int | None = None
    guide_enabled: bool | None = None
    guide_streaming_enabled: bool | None = None
    guide_streaming_ondemand_enabled: bool | None = None
    guide_custom_intro: str | None = Field(
        default=None, max_length=MAX_GUIDE_TEXT_LENGTH
    )
    guide_custom_streaming_note: str | None = Field(
        default=None, max_length=MAX_GUIDE_TEXT_LENGTH
    )


def _arena_assets_dir() -> Path:
    path = Path(RESOURCES_BASE_PATH) / "arena"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _load_raw_settings() -> dict[str, str]:
    ensure_arena_tables()
    values = dict(DEFAULT_SETTINGS)
    with sync_session() as session:
        rows = session.execute(
            select(arena_settings_table.c.key, arena_settings_table.c.value)
        ).all()
        for key, value in rows:
            values[key] = value
    return values


def _upsert_settings(updates: dict[str, str]) -> None:
    if not updates:
        return
    ensure_arena_tables()
    now = datetime.now(timezone.utc)
    with sync_session() as session:
        existing_keys = set(
            session.execute(
                select(arena_settings_table.c.key).where(
                    arena_settings_table.c.key.in_(updates.keys())
                )
            ).scalars()
        )
        for key, value in updates.items():
            if key in existing_keys:
                session.execute(
                    arena_settings_table.update()
                    .where(arena_settings_table.c.key == key)
                    .values(value=value, updated_at=now)
                )
            else:
                session.execute(
                    arena_settings_table.insert().values(
                        key=key, value=value, updated_at=now
                    )
                )
        session.commit()


def _recent_games_count(raw: dict[str, str]) -> int:
    try:
        count = int(raw.get("recent_games_count", ""))
    except ValueError:
        return DEFAULT_RECENT_GAMES_COUNT
    return count if count in RECENT_GAMES_COUNTS else DEFAULT_RECENT_GAMES_COUNT


def _build_config_response(raw: dict[str, str]) -> ArenaConfigResponse:
    theme = raw.get("theme", "neon")
    if theme not in AVAILABLE_THEMES:
        theme = "neon"

    logo_filename = raw.get("logo_filename", "").strip()
    logo_version = raw.get("logo_version", "").strip()
    logo_url: str | None = None
    if logo_filename and (_arena_assets_dir() / logo_filename).is_file():
        suffix = f"?v={logo_version}" if logo_version else ""
        logo_url = f"/api/arena/logo{suffix}"

    cfg = cm.get_config()
    containers = getattr(cfg, "STREAMING_CONTAINERS", None) or []
    streaming_configured = bool(getattr(cfg, "STREAMING_ENABLED", False) and containers)
    streaming_multi_node = bool(streaming_configured and len(containers) > 1)

    return ArenaConfigResponse(
        instance_title=raw.get("instance_title", "RomM Arena").strip() or "RomM Arena",
        instance_subtitle=raw.get("instance_subtitle", "").strip(),
        theme=theme,
        available_themes=list(AVAILABLE_THEMES),
        public_status_enabled=raw.get("public_status_enabled", "true").lower()
        == "true",
        public_recent_games_enabled=raw.get(
            "public_recent_games_enabled", "true"
        ).lower()
        == "true",
        recent_games_count=_recent_games_count(raw),
        guide_enabled=raw.get("guide_enabled", "true").lower() == "true",
        guide_streaming_enabled=raw.get("guide_streaming_enabled", "true").lower()
        == "true",
        guide_streaming_ondemand_enabled=raw.get(
            "guide_streaming_ondemand_enabled", "false"
        ).lower()
        == "true",
        guide_custom_intro=raw.get("guide_custom_intro", "").strip(),
        guide_custom_streaming_note=raw.get("guide_custom_streaming_note", "").strip(),
        streaming_configured=streaming_configured,
        streaming_multi_node=streaming_multi_node,
        logo_url=logo_url,
        arena_version=ARENA_VERSION,
    )


def get_arena_config() -> ArenaConfigResponse:
    """Return current RomM Arena public configuration."""
    return _build_config_response(_load_raw_settings())


def update_arena_settings(payload: ArenaSettingsUpdate) -> ArenaConfigResponse:
    """Persist validated RomM Arena admin settings."""
    updates: dict[str, str] = {}

    if payload.instance_title is not None:
        title = payload.instance_title.strip()
        if not title:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Instance title cannot be empty.",
            )
        updates["instance_title"] = title

    if payload.instance_subtitle is not None:
        updates["instance_subtitle"] = payload.instance_subtitle.strip()

    if payload.theme is not None:
        if payload.theme not in AVAILABLE_THEMES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported theme '{payload.theme}'.",
            )
        updates["theme"] = payload.theme

    if payload.public_status_enabled is not None:
        updates["public_status_enabled"] = (
            "true" if payload.public_status_enabled else "false"
        )

    if payload.public_recent_games_enabled is not None:
        updates["public_recent_games_enabled"] = (
            "true" if payload.public_recent_games_enabled else "false"
        )

    if payload.recent_games_count is not None:
        if payload.recent_games_count not in RECENT_GAMES_COUNTS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Recent games count must be 7, 14, 21 or 28.",
            )
        updates["recent_games_count"] = str(payload.recent_games_count)

    if payload.guide_enabled is not None:
        updates["guide_enabled"] = "true" if payload.guide_enabled else "false"

    if payload.guide_streaming_enabled is not None:
        updates["guide_streaming_enabled"] = (
            "true" if payload.guide_streaming_enabled else "false"
        )

    if payload.guide_streaming_ondemand_enabled is not None:
        updates["guide_streaming_ondemand_enabled"] = (
            "true" if payload.guide_streaming_ondemand_enabled else "false"
        )

    if payload.guide_custom_intro is not None:
        updates["guide_custom_intro"] = payload.guide_custom_intro.strip()

    if payload.guide_custom_streaming_note is not None:
        updates["guide_custom_streaming_note"] = (
            payload.guide_custom_streaming_note.strip()
        )

    _upsert_settings(updates)
    return get_arena_config()


def _remove_existing_logo_files() -> None:
    assets_dir = _arena_assets_dir()
    for file_path in assets_dir.glob("custom_logo.*"):
        if file_path.is_file():
            file_path.unlink(missing_ok=True)


async def save_arena_logo(file: UploadFile) -> ArenaConfigResponse:
    """Validate and store a custom instance logo under RESOURCES_BASE_PATH/arena."""
    content_type = (file.content_type or "").lower().split(";")[0].strip()
    ext = ALLOWED_LOGO_TYPES.get(content_type)
    if ext is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported logo format. Use PNG, JPEG, WebP, SVG, or ICO.",
        )

    data = await file.read(MAX_LOGO_BYTES + 1)
    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded logo file is empty.",
        )
    if len(data) > MAX_LOGO_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Logo file exceeds the 2 MB limit.",
        )

    # Reject inline scripts in uploaded SVGs.
    if ext == ".svg" and b"<script" in data.lower():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="SVG logos cannot contain script tags.",
        )

    _remove_existing_logo_files()
    filename = f"custom_logo{ext}"
    target = _arena_assets_dir() / filename
    target.write_bytes(data)

    version = str(int(datetime.now(timezone.utc).timestamp()))
    _upsert_settings({"logo_filename": filename, "logo_version": version})
    return get_arena_config()


def delete_arena_logo() -> ArenaConfigResponse:
    """Remove any custom instance logo and revert to the default RomM mark."""
    _remove_existing_logo_files()
    _upsert_settings({"logo_filename": "", "logo_version": ""})
    return get_arena_config()


def get_arena_logo_path() -> Path | None:
    """Return the filesystem path of the uploaded logo, if present."""
    raw = _load_raw_settings()
    filename = raw.get("logo_filename", "").strip()
    if not filename:
        return None
    candidate = (_arena_assets_dir() / Path(filename).name).resolve()
    base = _arena_assets_dir().resolve()
    if not candidate.is_relative_to(base) or not candidate.is_file():
        return None
    return candidate
