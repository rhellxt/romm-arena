"""The Lobby shows each online player's avatar, to visitors too."""

from pathlib import Path
from typing import Any

import pytest
from arena import status_service
from arena.settings_service import ArenaSettingsUpdate, update_arena_settings
from tests.auth_helpers import user_headers
from tests.factories import make_rom

from handler.database import db_user_handler
from handler.database.base_handler import sync_session
from handler.filesystem import fs_asset_handler
from models.rom import RomSiblingGroup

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
    assert url.startswith(f"/api/arena/avatars/{user.id}?ts=")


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


@pytest.mark.parametrize("count", [7, 14, 21, 28])
def test_recent_games_follow_the_chosen_count(client, online, mocker, count):
    recent = [
        {"id": i, "name": f"Game {i}", "platform_slug": "snes"} for i in range(28)
    ]
    mocker.patch(
        "arena.status_service._cached_kpis_and_recent",
        return_value={"kpis": {}, "recent_roms": recent},
    )
    update_arena_settings(ArenaSettingsUpdate(recent_games_count=count))

    body = client.get(STATUS_URL).json()
    update_arena_settings(ArenaSettingsUpdate(recent_games_count=28))

    assert body["recent_roms"] == recent[:count]


@pytest.mark.parametrize("count", [0, 8, 30])
def test_only_the_listed_recent_games_counts_are_accepted(client, admin_user, count):
    resp = client.patch(
        "/api/arena/settings",
        headers=user_headers(admin_user),
        json={"recent_games_count": count},
    )
    assert resp.status_code == 400


@pytest.fixture
def avatar_user(admin_user, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(fs_asset_handler, "base_path", tmp_path.resolve())
    avatar_dir = fs_asset_handler.build_avatar_path(user=admin_user)
    avatar = tmp_path / avatar_dir / "avatar.png"
    avatar.parent.mkdir(parents=True)
    avatar.write_bytes(b"png")
    return db_user_handler.update_user(
        admin_user.id, {"avatar_path": f"{avatar_dir}/avatar.png"}
    )


def _avatar(client, user, headers=None):
    return client.get(f"/api/arena/avatars/{user.id}", headers=headers or {})


def test_visitors_see_the_avatar_of_someone_online(client, avatar_user, online):
    online.return_value = [_presence(avatar_user, "browsing")]

    resp = _avatar(client, avatar_user)

    assert resp.status_code == 200
    assert resp.content == b"png"


def test_visitors_cannot_see_the_avatar_of_someone_offline(client, avatar_user, online):
    assert _avatar(client, avatar_user).status_code == 404


def test_players_see_any_avatar(client, avatar_user, viewer_user, online):
    assert _avatar(client, avatar_user, user_headers(viewer_user)).status_code == 200


def test_a_closed_lobby_hides_avatars_from_visitors(client, avatar_user, online):
    online.return_value = [_presence(avatar_user, "browsing")]
    update_arena_settings(ArenaSettingsUpdate(public_status_enabled=False))
    try:
        assert _avatar(client, avatar_user).status_code == 401
    finally:
        update_arena_settings(ArenaSettingsUpdate(public_status_enabled=True))


def test_no_avatar_is_a_404(client, admin_user, online):
    online.return_value = [_presence(admin_user, "browsing")]

    assert _avatar(client, admin_user).status_code == 404


@pytest.mark.parametrize("order", [("browsing", "playing"), ("playing", "browsing")])
def test_a_player_with_two_tabs_shows_once(client, admin_user, online, order):
    online.return_value = [_presence(admin_user, state) for state in order]

    body = client.get(STATUS_URL).json()

    assert [p["username"] for p in body["players_playing"]] == [admin_user.username]
    assert body["players_browsing"] == []
    assert body["players_listening"] == []


def test_listening_and_browsing_tabs_show_once(client, admin_user, online):
    online.return_value = [
        _presence(admin_user, "browsing"),
        _presence(admin_user, "listening"),
    ]

    body = client.get(STATUS_URL).json()

    assert [p["username"] for p in body["players_listening"]] == [admin_user.username]
    assert body["players_browsing"] == []


def test_recent_games_collapse_sibling_versions(platform):
    original = make_rom(platform, "Conker's Bad Fur Day (USA)", igdb_id=1234)
    translated = make_rom(platform, "Conker's Bad Fur Day (PT-BR)", igdb_id=1234)
    standalone = make_rom(platform, "Super Mario 64")

    with sync_session() as session:
        session.add_all(
            [
                RomSiblingGroup(rom_id=original.id, group_id=original.id),
                RomSiblingGroup(rom_id=translated.id, group_id=original.id),
            ]
        )
        session.commit()

    recent = status_service._query_kpis_and_recent()["recent_roms"]
    ids = [item["id"] for item in recent]

    assert standalone.id in ids
    assert translated.id in ids
    assert original.id not in ids


def test_recent_games_fetch_more_batches_when_siblings_fill_the_first(
    platform, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(status_service, "RECENT_ROMS_BATCH_SIZE", 2)
    older_standalone = make_rom(platform, "Wave Race 64")
    v1 = make_rom(platform, "Conker's Bad Fur Day (USA)")
    v2 = make_rom(platform, "Conker's Bad Fur Day (Europe)")
    v3 = make_rom(platform, "Conker's Bad Fur Day (PT-BR)")

    with sync_session() as session:
        session.add_all(
            [
                RomSiblingGroup(rom_id=v1.id, group_id=v1.id),
                RomSiblingGroup(rom_id=v2.id, group_id=v1.id),
                RomSiblingGroup(rom_id=v3.id, group_id=v1.id),
            ]
        )
        session.commit()
        recent = status_service._query_recent_roms(session, limit=2)

    assert [item["id"] for item in recent] == [v3.id, older_standalone.id]
