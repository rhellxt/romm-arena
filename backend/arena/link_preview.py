"""Link-preview tags for the SPA shell, filled from the instance's branding.

Crawlers that build link previews (chat apps, social networks) don't run
JavaScript, so nginx includes this fragment into index.html through SSI.
"""

from html import escape

from arena.settings_service import ArenaConfigResponse, get_arena_config
from starlette.requests import Request

from config import ROMM_BASE_URL
from logger.logger import log

# ROMM_BASE_URL's default when it isn't set: useless in a public URL.
_UNSET_BASE_URL = "http://0.0.0.0"


def _base_url(request: Request) -> str:
    if ROMM_BASE_URL and ROMM_BASE_URL.rstrip("/") != _UNSET_BASE_URL:
        return ROMM_BASE_URL.rstrip("/")
    proto = request.headers.get("x-forwarded-proto") or request.url.scheme
    host = request.headers.get("host") or request.url.netloc
    return f"{proto}://{host}"


def _meta(attr: str, name: str, content: str) -> str:
    return f'<meta {attr}="{name}" content="{escape(content, quote=True)}">'


def render_link_preview(config: ArenaConfigResponse, base_url: str) -> str:
    tags = [
        _meta("property", "og:type", "website"),
        _meta("property", "og:site_name", config.instance_title),
        _meta("property", "og:title", config.instance_title),
    ]
    if config.instance_subtitle:
        tags.append(_meta("property", "og:description", config.instance_subtitle))
        tags.append(_meta("name", "description", config.instance_subtitle))
    if config.logo_url:
        tags.append(_meta("property", "og:image", f"{base_url}{config.logo_url}"))
    tags.append(_meta("name", "twitter:card", "summary"))
    return "".join(tags)


def get_link_preview(request: Request) -> str:
    """Return the tags, or nothing when the settings can't be read."""
    try:
        return render_link_preview(get_arena_config(), _base_url(request))
    except Exception as exc:  # noqa: BLE001 - the page must load without them
        log.warning(f"Arena link preview unavailable: {exc}")
        return ""
