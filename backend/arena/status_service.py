"""Aggregated status dashboard service for RomM Arena."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Final

from arena.presence import list_presence_entries
from arena.settings_service import RECENT_GAMES_COUNTS, get_arena_config
from sqlalchemy import desc, func, select

from handler.activity_handler import activity_handler
from handler.database import db_rom_handler
from handler.database.base_handler import sync_session
from handler.filesystem import fs_asset_handler
from handler.netplay_handler import netplay_handler
from models.assets import Save, State
from models.platform import Platform
from models.rom import Rom, RomSiblingGroup
from models.user import User

SERVER_STARTED_AT: Final[datetime] = datetime.now(timezone.utc)
KPI_CACHE_TTL_SECONDS: Final[float] = 15.0
RECENT_ROMS_BATCH_SIZE: Final[int] = max(max(RECENT_GAMES_COUNTS) * 4, 100)
RECENT_ROMS_MAX_BATCHES: Final[int] = 20

_kpi_cache: tuple[float, dict[str, Any]] | None = None


def _cover_url(path: str | None) -> str | None:
    cleaned = (path or "").strip().lstrip("/")
    if not cleaned:
        return None
    if cleaned.startswith("assets/"):
        return f"/{cleaned}"
    return f"/assets/romm/resources/{cleaned}"


def _load_user_avatar_urls() -> dict[str, str]:
    """Map each lowercase username with an avatar to the Lobby's avatar endpoint URL."""
    with sync_session() as session:
        rows = session.execute(
            select(User.id, User.username, User.updated_at).where(
                User.avatar_path.is_not(None), User.avatar_path != ""
            )
        ).all()
    # The ts query busts the browser cache when the user uploads a new avatar.
    return {
        str(row.username).lower(): (
            f"/api/arena/avatars/{row.id}"
            f"?ts={int(row.updated_at.timestamp()) if row.updated_at else 0}"
        )
        for row in rows
    }


def _query_kpis_and_recent() -> dict[str, Any]:
    with sync_session() as session:
        roms_count = session.execute(select(func.count(Rom.id))).scalar_one()
        library_size_bytes = session.execute(
            select(func.coalesce(func.sum(Rom.fs_size_bytes), 0))
        ).scalar_one()
        platforms_count = session.execute(select(func.count(Platform.id))).scalar_one()
        saves_count = session.execute(select(func.count(Save.id))).scalar_one()
        states_count = session.execute(select(func.count(State.id))).scalar_one()
        users_count = session.execute(
            select(func.count(User.id)).where(User.enabled.is_(True))
        ).scalar_one()

        recent_roms = _query_recent_roms(session, max(RECENT_GAMES_COUNTS))

    return {
        "kpis": {
            "roms": int(roms_count or 0),
            "platforms": int(platforms_count or 0),
            "saves": int(saves_count or 0),
            "states": int(states_count or 0),
            "users": int(users_count or 0),
            "library_size_bytes": int(library_size_bytes or 0),
        },
        "recent_roms": recent_roms,
    }


def _query_recent_roms(session: Any, limit: int) -> list[dict[str, Any]]:
    """Fetch the newest unique games, collapsing RomM sibling groups."""
    recent_roms: list[dict[str, Any]] = []
    seen_keys: set[tuple[int, int]] = set()
    offset = 0

    for _ in range(RECENT_ROMS_MAX_BATCHES):
        rows = session.execute(
            select(
                Rom.id,
                Rom.name,
                Rom.fs_name_no_ext,
                Rom.path_cover_s,
                Platform.slug.label("platform_slug"),
                Platform.name.label("platform_name"),
                Rom.created_at,
                RomSiblingGroup.group_id,
            )
            .join(Platform, Platform.id == Rom.platform_id)
            .outerjoin(RomSiblingGroup, RomSiblingGroup.rom_id == Rom.id)
            .order_by(desc(Rom.created_at), desc(Rom.id))
            .offset(offset)
            .limit(RECENT_ROMS_BATCH_SIZE)
        ).all()

        if not rows:
            break

        for row in rows:
            dedup_key = (
                (0, int(row.group_id)) if row.group_id is not None else (1, int(row.id))
            )
            if dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)
            recent_roms.append(
                {
                    "id": int(row.id),
                    "name": row.name or row.fs_name_no_ext or f"ROM #{row.id}",
                    "platform_slug": row.platform_slug or "",
                    "platform_name": row.platform_name or row.platform_slug or "",
                    "cover_url": _cover_url(row.path_cover_s),
                    "created_at": (
                        row.created_at.isoformat() if row.created_at else None
                    ),
                }
            )
            if len(recent_roms) >= limit:
                return recent_roms

        if len(rows) < RECENT_ROMS_BATCH_SIZE:
            break
        offset += RECENT_ROMS_BATCH_SIZE

    return recent_roms


async def _cached_kpis_and_recent() -> dict[str, Any]:
    global _kpi_cache
    now = time.monotonic()
    if _kpi_cache is not None and (now - _kpi_cache[0]) < KPI_CACHE_TTL_SECONDS:
        return _kpi_cache[1]
    data = await asyncio.to_thread(_query_kpis_and_recent)
    _kpi_cache = (now, data)
    return data


def _lookup_rom_meta(
    rom_ids: list[int],
) -> dict[int, tuple[str, str, str, str | None]]:
    if not rom_ids:
        return {}
    with sync_session() as session:
        rows = session.execute(
            select(
                Rom.id,
                Rom.name,
                Rom.fs_name_no_ext,
                Rom.path_cover_s,
                Platform.slug,
                Platform.name.label("platform_name"),
            )
            .join(Platform, Platform.id == Rom.platform_id)
            .where(Rom.id.in_(rom_ids))
        ).all()
    return {
        int(row.id): (
            row.name or row.fs_name_no_ext or f"ROM #{row.id}",
            row.slug or "",
            row.platform_name or row.slug or "",
            _cover_url(row.path_cover_s),
        )
        for row in rows
    }


def _load_card_covers(rom_ids: set[int]) -> dict[int, str]:
    """Map each ROM to its large cover URL, or its small one when there is no large one."""
    if not rom_ids:
        return {}
    with sync_session() as session:
        rows = session.execute(
            select(Rom.id, Rom.path_cover_l, Rom.path_cover_s).where(
                Rom.id.in_(rom_ids)
            )
        ).all()
    covers: dict[int, str] = {}
    for row in rows:
        url = _cover_url(row.path_cover_l) or _cover_url(row.path_cover_s)
        if url:
            covers[int(row.id)] = url
    return covers


def _visible_rom_ids(rom_ids: set[int], can_see_rom: Callable[[Any], bool]) -> set[int]:
    visible: set[int] = set()
    for rom_id in rom_ids:
        rom = db_rom_handler.get_rom_visibility(rom_id)
        if rom is not None and can_see_rom(rom):
            visible.add(rom_id)
    return visible


async def list_open_netplay_rooms(
    can_see_rom: Callable[[Any], bool],
) -> dict[str, Any]:
    """Return the open Netplay rooms for ROMs the caller can see, enriched with metadata."""
    netplay_map = await netplay_handler.get_all()
    game_ids = {
        int(game_id)
        for room in netplay_map.values()
        if (game_id := str(room.get("game_id", ""))).isdecimal()
    }
    visible = await asyncio.to_thread(_visible_rom_ids, game_ids, can_see_rom)
    netplay_map = {
        session_id: room
        for session_id, room in netplay_map.items()
        if (game_id := str(room.get("game_id", ""))).isdecimal()
        and int(game_id) in visible
    }
    rom_ids: list[int] = []
    for room in netplay_map.values():
        try:
            gid = int(room.get("game_id", 0))
            if gid > 0:
                rom_ids.append(gid)
        except (TypeError, ValueError):
            continue

    rom_meta = await asyncio.to_thread(_lookup_rom_meta, rom_ids)
    rooms: list[dict[str, Any]] = []
    for session_id, room in netplay_map.items():
        try:
            gid = int(room.get("game_id", 0))
        except (TypeError, ValueError):
            gid = 0
        rom_name, platform_slug, platform_name, cover_url = rom_meta.get(
            gid, (f"ROM #{gid}" if gid else "", "", "", None)
        )
        players = room.get("players") or {}
        owner_sid = room.get("owner")
        host_name = next(
            (
                p.get("player_name", "Host")
                for p in players.values()
                if p.get("socketId") == owner_sid
            ),
            "Host",
        )
        rooms.append(
            {
                "session_id": session_id,
                "game_id": gid,
                "rom_name": rom_name,
                "platform_slug": platform_slug,
                "platform_name": platform_name,
                "cover_url": cover_url,
                "room_name": room.get("room_name") or session_id,
                "host_name": host_name,
                "current": len(players),
                "max": int(room.get("max_players") or 4),
                "has_password": bool(room.get("password")),
            }
        )
    rooms.sort(key=lambda r: (r["rom_name"].lower(), r["room_name"].lower()))
    return {"rooms": rooms, "ts": int(time.time())}


async def lobby_usernames() -> set[str]:
    """Lowercase names of everyone the Lobby lists right now."""
    active_games, presence_entries, netplay_map = await asyncio.gather(
        activity_handler.get_all_active(),
        list_presence_entries(),
        netplay_handler.get_all(),
    )
    names = [str(e.get("username") or "") for e in active_games]
    names += [str(e.get("username") or "") for e in presence_entries]
    for room in netplay_map.values():
        names += [
            str(p.get("player_name") or "")
            for p in (room.get("players") or {}).values()
        ]
    return {n.strip().lower() for n in names if n.strip()}


def _avatar_file(user_id: int) -> tuple[str, Path] | None:
    with sync_session() as session:
        row = session.execute(
            select(User.username, User.avatar_path).where(User.id == user_id)
        ).first()
    if row is None or not row.avatar_path:
        return None
    try:
        path = fs_asset_handler.validate_path(row.avatar_path)
    except ValueError:
        return None
    if not path.is_file():
        return None
    return str(row.username), path


async def get_lobby_avatar(user_id: int, signed_in: bool) -> Path | None:
    """A user's avatar file, if the caller may see it in the Lobby.

    Players see every avatar, like upstream's endpoint. Visitors see only the
    avatars of people the Lobby lists right now.
    """
    found = await asyncio.to_thread(_avatar_file, user_id)
    if found is None:
        return None
    username, path = found
    if not signed_in and username.lower() not in await lobby_usernames():
        return None
    return path


async def get_status_payload(signed_in: bool = False) -> dict[str, Any]:
    """Assemble live server status, KPIs, players online, and recent ROMs.

    Visitors get recent ROMs only when the public Lobby is set to show them.
    """
    config = get_arena_config()
    library_data, active_games, presence_entries, netplay_map = await asyncio.gather(
        _cached_kpis_and_recent(),
        activity_handler.get_all_active(),
        list_presence_entries(),
        netplay_handler.get_all(),
    )

    playing_by_user: dict[str, dict[str, Any]] = {}
    for entry in active_games:
        username = entry.get("username")
        if not username:
            continue
        playing_by_user[username] = {
            "username": username,
            "avatar_url": None,
            "rom_id": entry.get("rom_id"),
            "rom_name": entry.get("rom_name") or "",
            "platform_slug": entry.get("platform_slug") or "",
            "platform_name": entry.get("platform_name") or "",
            "cover_url": _cover_url(entry.get("rom_cover_path")),
            "device_type": entry.get("device_type") or "web",
            "started_at": entry.get("started_at"),
        }

    listening_by_user: dict[str, dict[str, Any]] = {}
    browsing_by_user: dict[str, dict[str, Any]] = {}

    for entry in presence_entries:
        username = str(entry.get("username") or "").strip()
        if not username or username in playing_by_user:
            continue
        state = entry.get("state")
        if state == "listening":
            listening_by_user[username] = {
                "username": username,
                "avatar_url": None,
                "track_title": entry.get("track_title") or "",
                "rom_name": entry.get("rom_name") or "",
                "platform_slug": entry.get("platform_slug") or "",
            }
        elif state == "playing":
            playing_by_user[username] = {
                "username": username,
                "avatar_url": None,
                "rom_id": entry.get("rom_id"),
                "rom_name": entry.get("rom_name") or "",
                "platform_slug": entry.get("platform_slug") or "",
                "platform_name": entry.get("platform_name") or "",
                "cover_url": None,
                "device_type": "web",
                "started_at": entry.get("started_at") or entry.get("updated_at"),
            }
        elif username not in listening_by_user:
            browsing_by_user[username] = {
                "username": username,
                "avatar_url": None,
            }

    # One card per person, whatever order their tabs came in: playing beats
    # listening, which beats browsing.
    for username in playing_by_user:
        listening_by_user.pop(username, None)
        browsing_by_user.pop(username, None)
    for username in listening_by_user:
        browsing_by_user.pop(username, None)

    netplay_rom_ids: list[int] = []
    for room in netplay_map.values():
        try:
            gid = int(room.get("game_id", 0))
            if gid > 0:
                netplay_rom_ids.append(gid)
        except (TypeError, ValueError):
            continue
    rom_lookup = await asyncio.to_thread(_lookup_rom_meta, netplay_rom_ids)

    playing_lower = {k.lower(): k for k in playing_by_user}
    browsing_lower = {k.lower(): k for k in browsing_by_user}

    for session_id, room in netplay_map.items():
        try:
            gid = int(room.get("game_id", 0))
        except (TypeError, ValueError):
            gid = 0
        rom_name, platform_slug, platform_name, cover_url = rom_lookup.get(
            gid, ("", "", "", None)
        )
        players = room.get("players") or {}
        owner_sid = room.get("owner")
        room_name = room.get("room_name") or session_id
        max_players = int(room.get("max_players") or 4)
        has_password = bool(room.get("password"))
        # Attach Netplay badge to matching active players, and surface RomP / Zero-ROM
        # netplay participants who do not send EmulatorJS activity heartbeats.
        for p in players.values():
            pname = str(p.get("player_name") or "").strip()
            if not pname:
                continue
            role = "host" if p.get("socketId") == owner_sid else "guest"
            badge = {
                "role": role,
                "room_name": room_name,
                "session_id": session_id,
                "current_players": len(players),
                "max_players": max_players,
                "has_password": has_password,
            }
            existing_key = playing_lower.get(pname.lower())
            if existing_key:
                playing_by_user[existing_key]["netplay"] = badge
                continue

            browsing_key = browsing_lower.pop(pname.lower(), None)
            if browsing_key:
                browsing_by_user.pop(browsing_key, None)
            playing_by_user[pname] = {
                "username": pname,
                "avatar_url": None,
                "rom_id": gid or None,
                "rom_name": rom_name,
                "platform_slug": platform_slug,
                "platform_name": platform_name,
                "cover_url": cover_url,
                "device_type": "netplay",
                "started_at": None,
                "netplay": badge,
            }
            playing_lower[pname.lower()] = pname

    avatar_urls = await asyncio.to_thread(_load_user_avatar_urls)
    # The small cover blurs when stretched over a whole card.
    card_covers = await asyncio.to_thread(
        _load_card_covers,
        {int(p["rom_id"]) for p in playing_by_user.values() if p.get("rom_id")},
    )
    for player in playing_by_user.values():
        if player.get("rom_id"):
            player["cover_url"] = (
                card_covers.get(int(player["rom_id"])) or player["cover_url"]
            )
    for group in (
        playing_by_user.values(),
        listening_by_user.values(),
        browsing_by_user.values(),
    ):
        for player in group:
            player["avatar_url"] = avatar_urls.get(str(player["username"]).lower())

    now = datetime.now(timezone.utc)
    uptime_seconds = max(0, int((now - SERVER_STARTED_AT).total_seconds()))

    return {
        "online": True,
        "started_at": SERVER_STARTED_AT.isoformat(),
        "uptime_seconds": uptime_seconds,
        "instance_title": config.instance_title,
        "instance_subtitle": config.instance_subtitle,
        "logo_url": config.logo_url,
        "kpis": library_data["kpis"],
        "players_playing": list(playing_by_user.values()),
        "players_listening": list(listening_by_user.values()),
        "players_browsing": list(browsing_by_user.values()),
        "recent_roms": (
            library_data["recent_roms"][: config.recent_games_count]
            if signed_in or config.public_recent_games_enabled
            else []
        ),
    }
