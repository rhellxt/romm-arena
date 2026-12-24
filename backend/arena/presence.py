"""Real-time per-tab presence and soundtrack listening tracking backed by Valkey."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Final, Literal

from pydantic import BaseModel, Field

from handler.redis_handler import async_cache

PRESENCE_KEY_PREFIX: Final[str] = "arena:presence:"
PRESENCE_TTL_SECONDS: Final[int] = 65


class PresenceHeartbeatPayload(BaseModel):
    tab_id: str = Field(..., min_length=1, max_length=64)
    online: bool = True
    state: Literal["browsing", "listening", "playing"] = "browsing"
    rom_id: int | None = None
    rom_name: str | None = Field(default=None, max_length=255)
    platform_slug: str | None = Field(default=None, max_length=64)
    platform_name: str | None = Field(default=None, max_length=128)
    track_title: str | None = Field(default=None, max_length=255)


def _presence_key(user_id: int, tab_id: str) -> str:
    safe_tab = "".join(ch for ch in tab_id if ch.isalnum() or ch in ("-", "_"))[:64]
    return f"{PRESENCE_KEY_PREFIX}{user_id}:{safe_tab or 'default'}"


async def update_presence(
    user_id: int,
    username: str,
    avatar_path: str,
    payload: PresenceHeartbeatPayload,
) -> None:
    """Store or clear a user tab's real-time presence in Valkey."""
    key = _presence_key(user_id, payload.tab_id)
    if not payload.online:
        await async_cache.delete(key)
        return

    now = datetime.now(timezone.utc).isoformat()
    started_at = now
    if payload.state == "playing":
        # Keep the start across heartbeats while the same game goes on.
        previous = await _read_entry(key)
        if (
            previous
            and previous.get("state") == "playing"
            and previous.get("rom_id") == payload.rom_id
            and previous.get("started_at")
        ):
            started_at = str(previous["started_at"])

    record = {
        "user_id": user_id,
        "username": username,
        "avatar_path": avatar_path or "",
        "state": payload.state,
        "rom_id": payload.rom_id,
        "rom_name": (payload.rom_name or "").strip(),
        "platform_slug": (payload.platform_slug or "").strip(),
        "platform_name": (payload.platform_name or "").strip(),
        "track_title": (payload.track_title or "").strip(),
        "started_at": started_at,
        "updated_at": now,
    }
    await async_cache.set(key, json.dumps(record), ex=PRESENCE_TTL_SECONDS)


def _parse_entry(raw: Any) -> dict[str, Any] | None:
    if not raw:
        return None
    try:
        text = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
        parsed = json.loads(text)
    except (ValueError, TypeError):
        return None
    if isinstance(parsed, dict) and parsed.get("username"):
        return parsed
    return None


async def _read_entry(key: str) -> dict[str, Any] | None:
    return _parse_entry(await async_cache.get(key))


async def list_presence_entries() -> list[dict[str, Any]]:
    """Return all non-expired presence entries currently in Valkey."""
    entries: list[dict[str, Any]] = []
    keys: list[Any] = []
    async for key in async_cache.scan_iter(match=f"{PRESENCE_KEY_PREFIX}*"):
        keys.append(key)

    if not keys:
        return entries

    raw_values = await async_cache.mget(keys)
    for raw in raw_values:
        entry = _parse_entry(raw)
        if entry is not None:
            entries.append(entry)
    return entries
