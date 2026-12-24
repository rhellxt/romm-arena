"""The Lobby shows each online player's avatar through upstream's avatar endpoint."""

from typing import Any

import pytest
from arena.settings_service import ArenaSettingsUpdate, update_arena_settings

from handler.database import db_user_handler

STATUS_URL = "/api/arena/status"


def _presence(user, state: str) -> dict[str, Any]:
    return {
        "user_id": user.id,
        "username": user.username,
        "avatar_path": user.avatar_path,
        "state": state,
        "rom_id": 1,
        "rom_name": "ActRaiser",
        "platform_slug": "snes",
        "platform_name": "Super Nintendo Entertainment System",
        "track_title": "",
        "updated_at": "2026-12-23T00:00:00+00:00",
    }


@pytest.fixture
def online(mocker):
    return mocker.patch("arena.status_service.list_presence_entries", return_value=[])


def _avatar_urls(client) -> dict[str, str | None]:
    resp = client.get(STATUS_URL)
    assert resp.status_code == 200
    body = resp.json()
    players = (
        body["players_playing"] + body["players_listening"] + body["players_browsing"]
    )
    return {p["username"]: p["avatar_url"] for p in players}


@pytest.mark.parametrize("state", ["playing", "listening", "browsing"])
def test_uses_the_avatar_endpoint(client, admin_user, online, state):
    user = db_user_handler.update_user(
        admin_user.id,
        {"avatar_path": f"users/{admin_user.fs_safe_folder_name}/profile/avatar.jpg"},
    )
    online.return_value = [_presence(user, state)]

    url = _avatar_urls(client)[user.username]

    assert url is not None
    assert url.startswith(f"/api/users/{user.id}/avatar?ts=")


def test_no_avatar_url_without_an_avatar(client, admin_user, online):
    online.return_value = [_presence(admin_user, "playing")]

    assert _avatar_urls(client)[admin_user.username] is None


@pytest.mark.parametrize("enabled", [True, False])
@pytest.mark.parametrize("signed_in", [True, False])
def test_recent_games_hide_only_from_visitors(
    client, admin_user, access_token, online, mocker, enabled, signed_in
):
    recent = [{"id": 1, "name": "ActRaiser", "platform_slug": "snes"}]
    mocker.patch(
        "arena.status_service._cached_kpis_and_recent",
        return_value={"kpis": {}, "recent_roms": recent},
    )
    update_arena_settings(ArenaSettingsUpdate(public_recent_games_enabled=enabled))
    headers = {"Authorization": f"Bearer {access_token}"} if signed_in else {}

    body = client.get(STATUS_URL, headers=headers).json()
    update_arena_settings(ArenaSettingsUpdate(public_recent_games_enabled=True))

    assert body["recent_roms"] == (recent if enabled or signed_in else [])
