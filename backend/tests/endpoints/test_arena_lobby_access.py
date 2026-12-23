"""The lobby is public by default, and an admin can close it to visitors."""

from unittest.mock import patch

import pytest
from tests.auth_helpers import user_headers

LOBBY_URLS = ["/api/arena/status", "/api/arena/rankings"]
SETTINGS_URL = "/api/arena/settings"


@pytest.fixture
def lobby_closed(client, admin_user):
    headers = user_headers(admin_user)
    resp = client.patch(
        SETTINGS_URL, headers=headers, json={"public_status_enabled": False}
    )
    assert resp.status_code == 200
    yield
    client.patch(SETTINGS_URL, headers=headers, json={"public_status_enabled": True})


@pytest.mark.parametrize("url", LOBBY_URLS)
def test_visitors_see_the_lobby_by_default(client, url):
    assert client.get(url).status_code == 200


@pytest.mark.parametrize("url", LOBBY_URLS)
def test_a_closed_lobby_refuses_visitors(client, lobby_closed, url):
    assert client.get(url).status_code == 401


@pytest.mark.parametrize("url", LOBBY_URLS)
def test_a_closed_lobby_refuses_the_kiosk_guest(client, lobby_closed, url):
    with patch("handler.auth.hybrid_auth.KIOSK_MODE", True):
        assert client.get(url).status_code == 401


@pytest.mark.parametrize("url", LOBBY_URLS)
def test_a_closed_lobby_stays_open_to_players(client, lobby_closed, viewer_user, url):
    assert client.get(url, headers=user_headers(viewer_user)).status_code == 200


def test_only_an_admin_can_close_the_lobby(client, viewer_user):
    resp = client.patch(
        SETTINGS_URL,
        headers=user_headers(viewer_user),
        json={"public_status_enabled": False},
    )
    assert resp.status_code == 403
