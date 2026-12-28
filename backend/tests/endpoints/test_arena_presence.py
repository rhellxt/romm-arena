"""A browser Guest's presence shows in the Lobby as playing, with its time."""

from datetime import datetime, timedelta, timezone

import pytest
from arena.db import arena_play_minutes_table, ensure_arena_tables
from arena.rankings_service import COLLECTOR_LOCK_KEY, collect_active_minutes_once
from tests.auth_helpers import user_headers

from handler.database.base_handler import sync_session
from handler.redis_handler import async_cache

PRESENCE_URL = "/api/arena/presence"
STATUS_URL = "/api/arena/status"


async def _clear():
    async for key in async_cache.scan_iter(match="arena:presence:*"):
        await async_cache.delete(key)
    await async_cache.delete(COLLECTOR_LOCK_KEY)
    ensure_arena_tables()
    with sync_session() as session:
        session.execute(arena_play_minutes_table.delete())
        session.commit()


@pytest.fixture(autouse=True)
async def clean_presence():
    await _clear()
    yield
    await _clear()


def _beat(client, user, **fields):
    body = {"tab_id": "tab-1", "online": True, **fields}
    resp = client.post(PRESENCE_URL, json=body, headers=user_headers(user))
    assert resp.status_code == 204


def _playing(client, user):
    players = client.get(STATUS_URL).json()["players_playing"]
    return next(p for p in players if p["username"] == user.username)


def _netplay_beat(client, user, rom_id=1):
    _beat(
        client,
        user,
        state="playing",
        rom_id=rom_id,
        rom_name="ToeJam & Earl",
        platform_slug="genesis",
        platform_name="Sega Mega Drive/Genesis",
    )


def test_a_browser_guest_shows_as_web_with_its_start(client, admin_user):
    before = datetime.now(timezone.utc) - timedelta(seconds=1)
    _netplay_beat(client, admin_user)

    player = _playing(client, admin_user)

    assert player["device_type"] == "web"
    assert player["rom_name"] == "ToeJam & Earl"
    assert datetime.fromisoformat(player["started_at"]) >= before


def test_the_start_holds_across_heartbeats(client, admin_user):
    _netplay_beat(client, admin_user)
    first = _playing(client, admin_user)["started_at"]

    _netplay_beat(client, admin_user)

    assert _playing(client, admin_user)["started_at"] == first


def test_another_game_starts_the_clock_again(client, admin_user, mocker):
    _netplay_beat(client, admin_user, rom_id=1)
    first = _playing(client, admin_user)["started_at"]
    later = datetime.now(timezone.utc) + timedelta(minutes=5)
    mocker.patch("arena.presence.datetime").now.return_value = later

    _netplay_beat(client, admin_user, rom_id=2)

    assert _playing(client, admin_user)["started_at"] != first


def _minutes(client, user) -> int:
    top = client.get("/api/arena/rankings").json()["daily"]["top_players"]
    return next((p["minutes"] for p in top if p["username"] == user.username), 0)


async def test_the_collector_credits_a_browser_guest(client, admin_user):
    _netplay_beat(client, admin_user)

    await collect_active_minutes_once()

    assert _minutes(client, admin_user) == 1


async def test_the_collector_counts_one_minute_for_both_sources(
    client, admin_user, mocker
):
    _netplay_beat(client, admin_user)
    mocker.patch(
        "arena.rankings_service.activity_handler.get_all_active",
        return_value=[{"username": admin_user.username, "rom_id": 1}],
    )

    await collect_active_minutes_once()

    assert _minutes(client, admin_user) == 1


async def test_the_collector_skips_browsing(client, admin_user):
    _beat(client, admin_user, state="browsing")

    await collect_active_minutes_once()

    assert _minutes(client, admin_user) == 0


async def test_rankings_day_follows_local_timezone(client, admin_user, mocker):
    # 22:00 UTC-3 is already the next day in UTC, but must stay in the local day.
    brt = timezone(timedelta(hours=-3))
    local_late_evening = datetime(2026, 12, 28, 22, 0, tzinfo=brt)
    mock_dt = mocker.patch("arena.rankings_service.datetime")
    mock_dt.now.side_effect = lambda tz=None: (
        local_late_evening.astimezone(tz) if tz else local_late_evening
    )

    _netplay_beat(client, admin_user)
    await collect_active_minutes_once()

    with sync_session() as session:
        buckets = [
            row[0]
            for row in session.execute(
                arena_play_minutes_table.select().with_only_columns(
                    arena_play_minutes_table.c.bucket_date
                )
            ).all()
        ]
    assert buckets == ["2026-12-28"]
    assert _minutes(client, admin_user) == 1
