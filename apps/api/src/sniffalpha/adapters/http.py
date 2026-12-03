from __future__ import annotations

import asyncio
import logging
import os
import ssl
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import httpx

from ..config import get_settings
from ..timeutil import iso, utcnow

log = logging.getLogger("sniffalpha.adapters")

SOURCES = [
    "binance_spot",
    "okx",
    "coinbase",
    "deribit",
    "alternative_me",
    "coingecko",
    "defillama",
    "rss",
]

USER_AGENT = "SniffAlpha/0.1 (+internal research)"


class SourceError(Exception):
    def __init__(self, source: str, message: str):
        super().__init__(f"{source}: {message}")
        self.source = source
        self.message = message


@dataclass
class SourceHealth:
    source: str
    status: str = "unknown"
    last_ok_at: str | None = None
    last_error: str | None = None
    last_error_at: str | None = None
    latency_ms: int | None = None

    def public(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "status": self.status,
            "last_ok_at": self.last_ok_at,
            "last_error": self.last_error,
            "latency_ms": self.latency_ms,
        }


_health: dict[str, SourceHealth] = {s: SourceHealth(s) for s in SOURCES}


def record_ok(source: str, latency_ms: int) -> None:
    h = _health.setdefault(source, SourceHealth(source))
    h.status = "ok"
    h.last_ok_at = iso(utcnow())
    h.latency_ms = latency_ms


def record_error(source: str, message: str, latency_ms: int | None = None) -> None:
    h = _health.setdefault(source, SourceHealth(source))
    h.status = "error"
    h.last_error = message[:300]
    h.last_error_at = iso(utcnow())
    if latency_ms is not None:
        h.latency_ms = latency_ms


def health_list() -> list[dict[str, Any]]:
    return [_health[s].public() for s in sorted(_health, key=lambda s: (SOURCES + [s]).index(s))]


def reset_health() -> None:
    for s in list(_health):
        _health[s] = SourceHealth(s)




@dataclass
class _Entry:
    value: Any
    expires: float
    stored: float = field(default_factory=time.monotonic)


_cache: dict[str, _Entry] = {}
_locks: dict[str, asyncio.Lock] = {}
STALE_GRACE_SECONDS = 15 * 60


def clear_cache() -> None:
    _cache.clear()
    _locks.clear()


class RateLimiter:
    enabled = True

    def __init__(self, calls: int, per: float) -> None:
        self.calls = calls
        self.per = per
        self._sent: deque[float] = deque()

    async def acquire(self) -> None:
        while RateLimiter.enabled:
            now = time.monotonic()
            while self._sent and now - self._sent[0] >= self.per:
                self._sent.popleft()
            if len(self._sent) < self.calls:
                self._sent.append(now)
                return
            await asyncio.sleep(self.per - (now - self._sent[0]))



_client: httpx.AsyncClient | None = None
_client_loop: asyncio.AbstractEventLoop | None = None


def _ssl_context() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    cafile = os.environ.get("SSL_CERT_FILE")
    if cafile and os.path.exists(cafile):
        ctx.load_verify_locations(cafile=cafile)
    return ctx


def get_client() -> httpx.AsyncClient:
    global _client, _client_loop
    loop = asyncio.get_running_loop()
    if _client is None or _client.is_closed or _client_loop is not loop:
        _client = httpx.AsyncClient(
            timeout=httpx.Timeout(get_settings().http_timeout),
            verify=_ssl_context(),
            follow_redirects=True,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json, */*"},
            trust_env=True,
        )
        _client_loop = loop
    return _client


async def close_client() -> None:
    global _client
    if _client is not None and not _client.is_closed:
        await _client.aclose()
    _client = None


def fetched_at(url: str, params: dict[str, Any] | None = None) -> float | None:
    entry = _cache.get(_cache_key(url, params))
    return None if entry is None else time.time() - (time.monotonic() - entry.stored)


def _cache_key(url: str, params: dict[str, Any] | None) -> str:
    if not params:
        return url
    return url + "?" + "&".join(f"{k}={params[k]}" for k in sorted(params))


async def fetch(
    source: str,
    url: str,
    *,
    params: dict[str, Any] | None = None,
    ttl: float = 30.0,
    parse: str = "json",
    check: Callable[[Any], None] | None = None,
    limiter: RateLimiter | None = None,
) -> Any:
    key = _cache_key(url, params)
    now = time.monotonic()
    entry = _cache.get(key)
    if entry is not None and entry.expires > now:
        return entry.value
    lock = _locks.setdefault(key, asyncio.Lock())
    async with lock:
        entry = _cache.get(key)
        now = time.monotonic()
        if entry is not None and entry.expires > now:
            return entry.value
        if limiter is not None:
            await limiter.acquire()
        started = time.perf_counter()
        try:
            resp = await get_client().get(url, params=params)
            latency = int((time.perf_counter() - started) * 1000)
            if resp.status_code != 200:
                raise SourceError(source, f"HTTP {resp.status_code}")
            value: Any = resp.json() if parse == "json" else resp.content
            if check is not None:
                check(value)
        except SourceError as exc:
            record_error(source, exc.message, int((time.perf_counter() - started) * 1000))
            return _stale_or_raise(source, key, exc)
        except httpx.TimeoutException:
            exc2 = SourceError(source, "timeout")
            record_error(source, exc2.message, int((time.perf_counter() - started) * 1000))
            return _stale_or_raise(source, key, exc2)
        except (httpx.HTTPError, ValueError) as exc:
            exc2 = SourceError(source, f"{type(exc).__name__}: {exc}"[:200])
            record_error(source, exc2.message, int((time.perf_counter() - started) * 1000))
            return _stale_or_raise(source, key, exc2)
        record_ok(source, latency)
        _cache[key] = _Entry(value=value, expires=time.monotonic() + ttl)
        return value


def _stale_or_raise(source: str, key: str, exc: SourceError) -> Any:
    entry = _cache.get(key)
    if entry is not None and time.monotonic() - entry.stored < STALE_GRACE_SECONDS:
        log.warning("serving stale cache for %s after error: %s", source, exc.message)
        return entry.value
    raise exc


def to_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    if f != f or f in (float("inf"), float("-inf")):
        return None
    return f
