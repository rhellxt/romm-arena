"""Netplay players whose socket died with a restart leave their rooms."""

import time
from unittest.mock import AsyncMock

import pytest
from arena import netplay_reaper
from arena.netplay_reaper import GRACE_SECONDS, sweep_once

from handler.netplay_handler import NetplayPlayerInfo, netplay_handler
from handler.redis_handler import async_cache
from handler.socket_handler import netplay_socket_handler

ROOM = "room-1"


def _player(sid: str, name: str) -> NetplayPlayerInfo:
    return NetplayPlayerInfo(socketId=sid, player_name=name, userid=name, playerId=None)


async def _clear():
    await async_cache.delete(netplay_handler.hash_name, netplay_reaper.LOCK_KEY)
    for prefix in (netplay_reaper.ALIVE_PREFIX, netplay_reaper.UNSEEN_PREFIX):
        async for key in async_cache.scan_iter(match=f"{prefix}*"):
            await async_cache.delete(key)


@pytest.fixture(autouse=True)
async def clean(mocker):
    await _clear()
    mocker.patch.object(netplay_socket_handler.socket_server, "emit", AsyncMock())
    yield
    await _clear()


@pytest.fixture
def clock(mocker):
    now = {"t": 1_000_000}
    mocker.patch.object(time, "time", side_effect=lambda: now["t"])
    return now


@pytest.fixture
def live(mocker):
    sids: set[str] = set()
    mocker.patch.object(netplay_reaper, "_is_local", side_effect=lambda s: s in sids)
    return sids


async def _room(owner: str, *players: NetplayPlayerInfo) -> None:
    await netplay_handler.set(
        ROOM,
        {
            "owner": owner,
            "players": {str(p["userid"]): p for p in players},
            "peers": [],
            "room_name": "test gameplay",
            "game_id": "20",
            "domain": None,
            "password": None,
            "max_players": 4,
        },
    )


async def _sweep_past_grace(clock) -> None:
    await sweep_once()
    clock["t"] += GRACE_SECONDS
    await async_cache.delete(netplay_reaper.LOCK_KEY)
    await sweep_once()


async def test_a_dead_player_leaves_and_the_host_stays(clock, live):
    live.add("host-sid")
    await _room("host-sid", _player("host-sid", "admin"), _player("dead", "testuser"))

    await _sweep_past_grace(clock)

    room = await netplay_handler.get(ROOM)
    assert room is not None
    assert list(room["players"]) == ["admin"]
    assert room["owner"] == "host-sid"


async def test_a_dead_host_hands_the_room_over(clock, live):
    live.add("guest-sid")
    await _room("dead", _player("dead", "admin"), _player("guest-sid", "testuser"))

    await _sweep_past_grace(clock)

    room = await netplay_handler.get(ROOM)
    assert room is not None
    assert room["owner"] == "guest-sid"


async def test_a_room_of_dead_players_is_deleted(clock, live):
    await _room("dead", _player("dead", "testuser"))

    await _sweep_past_grace(clock)

    assert await netplay_handler.get(ROOM) is None


async def test_a_player_is_kept_within_the_grace(clock, live):
    await _room("dead", _player("dead", "testuser"))

    await sweep_once()
    clock["t"] += GRACE_SECONDS - 1
    await async_cache.delete(netplay_reaper.LOCK_KEY)
    await sweep_once()

    assert await netplay_handler.get(ROOM) is not None


async def test_a_socket_alive_on_another_worker_is_kept(clock, live):
    await _room("other-sid", _player("other-sid", "testuser"))
    # Another worker marked it on its own sweep.
    await async_cache.set(f"{netplay_reaper.ALIVE_PREFIX}other-sid", "1", ex=90)

    await _sweep_past_grace(clock)

    assert await netplay_handler.get(ROOM) is not None
