"""The Arena lobby lists rooms across games, but only for roms the caller can see."""

from typing import cast
from unittest.mock import AsyncMock, Mock

import pytest
from tests.auth_helpers import hide, user_headers

from handler.netplay_handler import NetplayPlayerInfo, NetplayRoom, netplay_handler
from models.permission import PermEntity

ROOMS_URL = "/api/arena/netplay/rooms"


def _room(game_id: str) -> NetplayRoom:
    return NetplayRoom(
        owner="sid",
        players={
            "p": NetplayPlayerInfo(
                socketId="sid", player_name="Player p", userid="p", playerId=None
            )
        },
        peers=[],
        room_name="Room",
        game_id=game_id,
        domain=None,
        password=None,
        max_players=4,
    )


@pytest.fixture
def rooms(mocker) -> Mock:
    return cast(
        Mock,
        mocker.patch.object(netplay_handler, "get_all", AsyncMock(return_value={})),
    )


def _listed(client, user) -> list[str]:
    resp = client.get(ROOMS_URL, headers=user_headers(user))
    assert resp.status_code == 200
    return [room["session_id"] for room in resp.json()["rooms"]]


def test_lists_a_room_for_a_visible_rom(client, viewer_user, rom, rooms):
    rooms.return_value = {"room-1": _room(str(rom.id))}

    assert _listed(client, viewer_user) == ["room-1"]


def test_leaves_out_a_room_for_a_hidden_rom(client, viewer_user, rom, rooms):
    hide(PermEntity.ROMS, rom.id, user_id=viewer_user.id)
    rooms.return_value = {"room-1": _room(str(rom.id))}

    assert _listed(client, viewer_user) == []


def test_leaves_out_rooms_without_a_known_rom(client, viewer_user, rooms):
    rooms.return_value = {"gone": _room("999999"), "broken": _room("x")}

    assert _listed(client, viewer_user) == []


def test_anonymous_callers_are_refused(client, rooms):
    assert client.get(ROOMS_URL).status_code == 401
    rooms.assert_not_awaited()
