"""The link-preview tags nginx includes into index.html follow the branding."""

from unittest.mock import patch

import pytest
from arena.settings_service import get_arena_config
from tests.auth_helpers import user_headers

META_URL = "/api/arena/meta"
SETTINGS_URL = "/api/arena/settings"


@pytest.fixture
def branded(client, admin_user):
    headers = user_headers(admin_user)
    resp = client.patch(
        SETTINGS_URL,
        headers=headers,
        json={"instance_title": 'Club "A" & <B>', "instance_subtitle": "Play together"},
    )
    assert resp.status_code == 200
    yield
    client.patch(
        SETTINGS_URL,
        headers=headers,
        json={"instance_title": "RomM Arena", "instance_subtitle": ""},
    )


def test_visitors_get_the_default_title(client):
    resp = client.get(META_URL)
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/html")
    assert '<meta property="og:title" content="RomM Arena">' in resp.text
    assert "og:description" not in resp.text
    assert "og:image" not in resp.text


def test_tags_follow_the_branding_and_are_escaped(client, branded):
    text = client.get(META_URL).text
    assert (
        '<meta property="og:title" content="Club &quot;A&quot; &amp; &lt;B&gt;">'
        in text
    )
    assert '<meta property="og:description" content="Play together">' in text
    assert "<B>" not in text


def test_the_image_uses_the_public_base_url(client):
    config = get_arena_config().model_copy(update={"logo_url": "/api/arena/logo?v=1"})
    with (
        patch("arena.link_preview.ROMM_BASE_URL", "https://games.example/"),
        patch("arena.link_preview.get_arena_config", return_value=config),
    ):
        text = client.get(META_URL).text
    assert (
        '<meta property="og:image" content="https://games.example/api/arena/logo?v=1">'
        in text
    )


def test_a_settings_failure_gives_an_empty_fragment(client):
    with patch(
        "arena.link_preview.get_arena_config", side_effect=RuntimeError("db down")
    ):
        resp = client.get(META_URL)
    assert resp.status_code == 200
    assert resp.text == ""
