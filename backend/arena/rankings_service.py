"""Periodic play-time collector and Daily/Weekly/Monthly rankings service."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta, timezone
from typing import Any, Final

from arena.db import arena_play_minutes_table, ensure_arena_tables
from arena.presence import list_presence_entries
from sqlalchemy import desc, func, select

from handler.activity_handler import activity_handler
from handler.database.base_handler import sync_session
from handler.redis_handler import async_cache
from logger.logger import log

COLLECTOR_INTERVAL_SECONDS: Final[int] = 60
COLLECTOR_LOCK_KEY: Final[str] = "arena:rankings_collector_lock"
COLLECTOR_LOCK_TTL_SECONDS: Final[int] = 55
TOP_LIMIT: Final[int] = 10


def _local_today() -> date:
    """Return today's date in the server's local timezone (follows TZ)."""
    return datetime.now().astimezone().date()


def _today_bucket() -> str:
    return _local_today().strftime("%Y-%m-%d")


def _record_minutes_sync(entries: Sequence[Mapping[str, Any]]) -> None:
    if not entries:
        return
    ensure_arena_tables()
    bucket = _today_bucket()
    now = datetime.now(timezone.utc)

    # Deduplicate by (username, rom_id) so multiple tabs do not double-count.
    unique: dict[tuple[str, int], Mapping[str, Any]] = {}
    for entry in entries:
        username = str(entry.get("username") or "").strip()
        rom_id = entry.get("rom_id")
        if not username or rom_id is None:
            continue
        try:
            rom_id_int = int(rom_id)
        except (TypeError, ValueError):
            continue
        unique[(username, rom_id_int)] = entry

    if not unique:
        return

    with sync_session() as session:
        for (username, rom_id_int), entry in unique.items():
            existing = session.execute(
                select(arena_play_minutes_table.c.minutes).where(
                    arena_play_minutes_table.c.bucket_date == bucket,
                    arena_play_minutes_table.c.username == username,
                    arena_play_minutes_table.c.rom_id == rom_id_int,
                )
            ).scalar_one_or_none()

            rom_name = str(entry.get("rom_name") or f"ROM #{rom_id_int}")[:255]
            platform_slug = str(entry.get("platform_slug") or "")[:64]
            platform_name = str(entry.get("platform_name") or platform_slug)[:128]

            if existing is None:
                session.execute(
                    arena_play_minutes_table.insert().values(
                        bucket_date=bucket,
                        username=username,
                        rom_id=rom_id_int,
                        rom_name=rom_name,
                        platform_slug=platform_slug,
                        platform_name=platform_name,
                        minutes=1,
                        updated_at=now,
                    )
                )
            else:
                session.execute(
                    arena_play_minutes_table.update()
                    .where(
                        arena_play_minutes_table.c.bucket_date == bucket,
                        arena_play_minutes_table.c.username == username,
                        arena_play_minutes_table.c.rom_id == rom_id_int,
                    )
                    .values(
                        minutes=existing + 1,
                        rom_name=rom_name,
                        platform_slug=platform_slug,
                        platform_name=platform_name,
                        updated_at=now,
                    )
                )
        session.commit()


async def collect_active_minutes_once() -> None:
    """Acquire a distributed Valkey lock and credit 1 minute to active players."""
    acquired = await async_cache.set(
        COLLECTOR_LOCK_KEY, "1", ex=COLLECTOR_LOCK_TTL_SECONDS, nx=True
    )
    if not acquired:
        return

    entries: list[Mapping[str, Any]] = list(await activity_handler.get_all_active())
    # A browser Netplay Guest sends no game activity, only presence.
    try:
        presence = await list_presence_entries()
    except Exception:
        log.warning("RomM Arena collector could not read presence", exc_info=True)
        presence = []
    entries += [e for e in presence if e.get("state") == "playing"]
    if entries:
        await asyncio.to_thread(_record_minutes_sync, entries)


async def start_rankings_collector() -> None:
    """Background loop crediting active gameplay minutes every 60 seconds."""
    while True:
        try:
            await asyncio.sleep(COLLECTOR_INTERVAL_SECONDS)
            await collect_active_minutes_once()
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("RomM Arena rankings collector tick failed")


def _query_period(since_date: str) -> dict[str, list[dict[str, Any]]]:
    t = arena_play_minutes_table
    with sync_session() as session:
        player_rows = session.execute(
            select(
                t.c.username,
                func.sum(t.c.minutes).label("minutes"),
                func.count(func.distinct(t.c.rom_id)).label("unique_games"),
            )
            .where(t.c.bucket_date >= since_date)
            .group_by(t.c.username)
            .order_by(desc("minutes"), t.c.username)
            .limit(TOP_LIMIT)
        ).all()

        game_rows = session.execute(
            select(
                t.c.rom_id,
                func.max(t.c.rom_name).label("rom_name"),
                func.max(t.c.platform_slug).label("platform_slug"),
                func.max(t.c.platform_name).label("platform_name"),
                func.sum(t.c.minutes).label("minutes"),
                func.count(func.distinct(t.c.username)).label("unique_players"),
            )
            .where(t.c.bucket_date >= since_date)
            .group_by(t.c.rom_id)
            .order_by(desc("minutes"), t.c.rom_id)
            .limit(TOP_LIMIT)
        ).all()

    return {
        "top_players": [
            {
                "username": row.username,
                "minutes": int(row.minutes or 0),
                "unique_games": int(row.unique_games or 0),
            }
            for row in player_rows
        ],
        "top_games": [
            {
                "rom_id": int(row.rom_id),
                "rom_name": row.rom_name or f"ROM #{row.rom_id}",
                "platform_slug": row.platform_slug or "",
                "platform_name": row.platform_name or row.platform_slug or "",
                "minutes": int(row.minutes or 0),
                "unique_players": int(row.unique_players or 0),
            }
            for row in game_rows
        ],
    }


def get_rankings(username: str | None = None) -> dict[str, Any]:
    """Return daily, weekly, and monthly rankings plus optional user lifetime total."""
    ensure_arena_tables()
    today = _local_today()
    daily_since = today.strftime("%Y-%m-%d")
    weekly_since = (today - timedelta(days=6)).strftime("%Y-%m-%d")
    monthly_since = (today - timedelta(days=29)).strftime("%Y-%m-%d")

    user_total_minutes: int | None = None
    if username:
        t = arena_play_minutes_table
        with sync_session() as session:
            total = session.execute(
                select(func.sum(t.c.minutes)).where(t.c.username == username)
            ).scalar_one_or_none()
            user_total_minutes = int(total or 0)

    return {
        "daily": _query_period(daily_since),
        "weekly": _query_period(weekly_since),
        "monthly": _query_period(monthly_since),
        "user_total_minutes": user_total_minutes,
    }
