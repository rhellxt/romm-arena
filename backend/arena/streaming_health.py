"""Native streaming broker healthcheck (Streaming Offline Gate).

Probes configured streaming brokers concurrently with a short timeout and
caches results for 20 seconds so offline hosts (e.g. on-demand GPU nodes) are
automatically hidden from `/api/streaming/config` without hardcoded hostnames.
"""

from __future__ import annotations

import asyncio
import time
from typing import Final

import httpx

from handler.streaming.config import ResolvedContainer, containers_for_platform

HEALTH_CACHE_TTL_SECONDS: Final[float] = 20.0
HEALTH_CONNECT_TIMEOUT: Final[float] = 0.6
HEALTH_READ_TIMEOUT: Final[float] = 0.9

# Maps broker_host -> (checked_at_monotonic, is_online)
_health_cache: dict[str, tuple[float, bool]] = {}
_inflight: dict[str, asyncio.Task[bool]] = {}


def _health_url(container: ResolvedContainer) -> str | None:
    broker = (container.broker_host or "").strip().rstrip("/")
    if not broker:
        return None
    suffix = "/api/health" if container.is_webstation else "/health"
    return f"{broker}{suffix}"


async def _probe_broker(url: str) -> bool:
    timeout = httpx.Timeout(
        connect=HEALTH_CONNECT_TIMEOUT,
        read=HEALTH_READ_TIMEOUT,
        write=HEALTH_READ_TIMEOUT,
        pool=HEALTH_READ_TIMEOUT,
    )
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
            resp = await client.get(url)
            return resp.status_code < 500
    except httpx.HTTPError:
        return False


async def is_container_online(container: ResolvedContainer) -> bool:
    """Return True if the container's broker responds, using a 20s TTL cache."""
    url = _health_url(container)
    if url is None:
        return True

    now = time.monotonic()
    cached = _health_cache.get(url)
    if cached is not None and (now - cached[0]) < HEALTH_CACHE_TTL_SECONDS:
        return cached[1]

    task = _inflight.get(url)
    if task is None:
        task = asyncio.create_task(_probe_broker(url))
        _inflight[url] = task

    try:
        online = await asyncio.shield(task)
    finally:
        if _inflight.get(url) is task and task.done():
            _inflight.pop(url, None)

    _health_cache[url] = (time.monotonic(), online)
    return online


async def filter_online_targets(
    targets: list[ResolvedContainer],
) -> list[ResolvedContainer]:
    """Keep only platform targets that have at least one online broker container."""
    if not targets:
        return []

    pools: list[list[ResolvedContainer]] = [
        containers_for_platform(c.platform) or [c] for c in targets
    ]
    unique_by_url: dict[str, ResolvedContainer] = {}
    for pool in pools:
        for member in pool:
            url = _health_url(member)
            if url is not None and url not in unique_by_url:
                unique_by_url[url] = member

    if not unique_by_url:
        return targets

    urls = list(unique_by_url.keys())
    statuses = await asyncio.gather(
        *(is_container_online(unique_by_url[u]) for u in urls)
    )
    online_by_url = dict(zip(urls, statuses, strict=True))

    result: list[ResolvedContainer] = []
    for target, pool in zip(targets, pools, strict=True):
        online_member = next(
            (
                m
                for m in pool
                if (u := _health_url(m)) is None or online_by_url.get(u, False)
            ),
            None,
        )
        if online_member is not None:
            result.append(online_member)
    return result
