"""Removes Netplay players whose socket is gone, such as after a server restart.

A restart kills the sockets without running their `disconnect` handler, so
their players stay in `netplay:rooms` and the room never empties. Socket.IO
only knows the sockets of its own worker, so each worker marks its live ones
in Valkey, and one worker at a time removes the players nobody marked.
"""

from __future__ import annotations

import asyncio
import time
from typing import Final

from endpoints.sockets.netplay import _handle_leave
from handler.netplay_handler import netplay_handler
from handler.redis_handler import async_cache
from handler.socket_handler import netplay_socket_handler
from logger.logger import log

SWEEP_INTERVAL_SECONDS: Final[int] = 30
# A live socket is marked every sweep; three missed sweeps mean it is gone.
ALIVE_TTL_SECONDS: Final[int] = 90
GRACE_SECONDS: Final[int] = 90
NAMESPACE: Final[str] = "/"
ALIVE_PREFIX: Final[str] = "arena:netplay:alive:"
UNSEEN_PREFIX: Final[str] = "arena:netplay:unseen:"
LOCK_KEY: Final[str] = "arena:netplay:reaper_lock"


def _is_local(sid: str) -> bool:
    manager = netplay_socket_handler.socket_server.manager
    return bool(manager.is_connected(sid, NAMESPACE))


async def sweep_once() -> int:
    """Mark this worker's live players, then remove the dead ones. Returns how many."""
    rooms = await netplay_handler.get_all()
    if not rooms:
        return 0

    for room in rooms.values():
        for player in room.get("players", {}).values():
            sid = player.get("socketId")
            if sid and _is_local(sid):
                await async_cache.set(f"{ALIVE_PREFIX}{sid}", "1", ex=ALIVE_TTL_SECONDS)
                await async_cache.delete(f"{UNSEEN_PREFIX}{sid}")

    if not await async_cache.set(LOCK_KEY, "1", ex=SWEEP_INTERVAL_SECONDS - 5, nx=True):
        return 0

    now = int(time.time())
    removed = 0
    for session_id, room in rooms.items():
        for player_id, player in list(room.get("players", {}).items()):
            sid = player.get("socketId")
            if not sid or await async_cache.exists(f"{ALIVE_PREFIX}{sid}"):
                continue
            # A socket that just joined on another worker is marked on its next
            # sweep, so wait out the grace before calling it gone.
            unseen_key = f"{UNSEEN_PREFIX}{sid}"
            await async_cache.set(unseen_key, str(now), ex=GRACE_SECONDS * 4, nx=True)
            since = await async_cache.get(unseen_key)
            try:
                since_ts = int(since) if since is not None else now
            except (TypeError, ValueError):
                since_ts = now
            if now - since_ts < GRACE_SECONDS:
                continue
            await _handle_leave(sid, session_id, player_id)
            await async_cache.delete(unseen_key)
            removed += 1
            log.info(
                f"RomM Arena removed Netplay player {player.get('player_name')!r} "
                f"from room {session_id}: its socket is gone"
            )
    return removed


async def start_netplay_reaper() -> None:
    """Background loop removing dead Netplay players every 30 seconds."""
    while True:
        try:
            await asyncio.sleep(SWEEP_INTERVAL_SECONDS)
            await sweep_once()
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("RomM Arena Netplay reaper tick failed")
