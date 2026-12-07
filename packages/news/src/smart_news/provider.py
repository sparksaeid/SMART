"""News feed port with cache, retries and a keyless Forex Factory adapter."""

from __future__ import annotations

import asyncio
import json
import urllib.request
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol

from smart_news.normalize import NewsEvent, NewsSchemaError, normalize_events

FOREX_FACTORY_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"


class NewsProviderError(RuntimeError):
    """The calendar cannot be fetched or validated after retries."""


class NewsProvider(Protocol):
    async def load(self) -> tuple[NewsEvent, ...]: ...


@dataclass(frozen=True, slots=True)
class CacheEntry:
    payload: str
    fetched_at: datetime


class NewsCache(Protocol):
    def get(self, key: str) -> CacheEntry | None: ...

    def set(self, key: str, entry: CacheEntry) -> None: ...


class MemoryNewsCache:
    def __init__(self) -> None:
        self._values: dict[str, CacheEntry] = {}

    def get(self, key: str) -> CacheEntry | None:
        return self._values.get(key)

    def set(self, key: str, entry: CacheEntry) -> None:
        self._values[key] = entry


class ForexFactoryFeed:
    def __init__(
        self,
        fetch: Callable[[], Awaitable[str]],
        *,
        cache: NewsCache | None = None,
        ttl: timedelta = timedelta(minutes=30),
        retries: int = 2,
        clock: Callable[[], datetime] | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        if retries < 0:
            raise ValueError("retries must not be negative")
        self._fetch = fetch
        self._cache = cache or MemoryNewsCache()
        self._ttl = ttl
        self._retries = retries
        self._clock = clock or (lambda: datetime.now(UTC))
        self._sleep = sleep

    @classmethod
    def from_url(
        cls,
        url: str = FOREX_FACTORY_URL,
        *,
        cache: NewsCache | None = None,
        ttl: timedelta = timedelta(minutes=30),
        retries: int = 2,
    ) -> ForexFactoryFeed:
        async def fetch() -> str:
            return await asyncio.to_thread(_read_url, url)

        return cls(fetch, cache=cache, ttl=ttl, retries=retries)

    async def load(self) -> tuple[NewsEvent, ...]:
        now = self._clock()
        cached = self._cache.get("forex-factory")
        if cached is not None and now - cached.fetched_at <= self._ttl:
            return normalize_events(json.loads(cached.payload))

        last: Exception | None = None
        for attempt in range(self._retries + 1):
            try:
                payload = await self._fetch()
                events = normalize_events(json.loads(payload))
                self._cache.set("forex-factory", CacheEntry(payload, now))
                return events
            except (OSError, ValueError, NewsSchemaError) as exc:
                last = exc
                if attempt < self._retries:
                    await self._sleep(0.5 * (2**attempt))
        raise NewsProviderError("calendar feed failed after retries") from last


def _read_url(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "Smart/1.0"})  # noqa: S310
    with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310
        payload = response.read()
    return bytes(payload).decode("utf-8")
