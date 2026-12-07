"""Feed cache, TTL, retries and typed failure behavior."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest
from smart_news.provider import ForexFactoryFeed, MemoryNewsCache, NewsProviderError

PAYLOAD = json.dumps(
    [
        {
            "title": "Retail Sales",
            "currency": "USD",
            "impact": "high",
            "time": "2026-12-08T13:30:00Z",
        }
    ]
)


class Fetcher:
    def __init__(self, *results: str | Exception) -> None:
        self.results = list(results)
        self.calls = 0

    async def __call__(self) -> str:
        self.calls += 1
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


async def no_sleep(_: float) -> None:
    return None


def clock_at(moment: list[datetime]) -> Callable[[], datetime]:
    return lambda: moment[0]


@pytest.mark.asyncio
async def test_cache_avoids_the_second_fetch_until_ttl() -> None:
    now = [datetime(2026, 12, 8, 9, 0, tzinfo=UTC)]
    fetcher = Fetcher(PAYLOAD, PAYLOAD)
    feed = ForexFactoryFeed(
        fetcher,
        cache=MemoryNewsCache(),
        clock=clock_at(now),
        sleep=no_sleep,
    )

    first = await feed.load()
    second = await feed.load()
    assert first == second
    assert fetcher.calls == 1

    now[0] += timedelta(minutes=31)
    await feed.load()
    assert fetcher.calls == 2


@pytest.mark.asyncio
async def test_retries_then_succeeds_and_exhaustion_is_typed() -> None:
    fetcher = Fetcher(OSError("down"), OSError("down"), PAYLOAD)
    feed = ForexFactoryFeed(fetcher, retries=2, sleep=no_sleep)
    assert len(await feed.load()) == 1
    assert fetcher.calls == 3

    failing = Fetcher(OSError("down"), OSError("down"), OSError("down"))
    with pytest.raises(NewsProviderError):
        await ForexFactoryFeed(failing, retries=2, sleep=no_sleep).load()
    assert failing.calls == 3


@pytest.mark.asyncio
async def test_malformed_payload_is_rejected_after_retries() -> None:
    fetcher = Fetcher("{}", "{}", "{}")
    with pytest.raises(NewsProviderError):
        await ForexFactoryFeed(fetcher, retries=2, sleep=no_sleep).load()
    assert fetcher.calls == 3
