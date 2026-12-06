"""Async lock implementations for background jobs."""

from __future__ import annotations

from typing import Any, Protocol
from uuid import uuid4


class Lock(Protocol):
    async def acquire(self, key: str, ttl: int) -> bool: ...

    async def release(self, key: str) -> None: ...


class MemoryLock:
    """In-process lock for tests and single-worker runs."""

    def __init__(self) -> None:
        self._held: set[str] = set()

    async def acquire(self, key: str, ttl: int) -> bool:
        del ttl
        if key in self._held:
            return False
        self._held.add(key)
        return True

    async def release(self, key: str) -> None:
        self._held.discard(key)


class RedisLock:
    """Redis SET NX lock with a compare-and-delete release."""

    def __init__(self, redis: Any) -> None:
        self._redis = redis
        self._tokens: dict[str, str] = {}

    async def acquire(self, key: str, ttl: int) -> bool:
        token = uuid4().hex
        acquired = await self._redis.set(key, token, nx=True, ex=ttl)
        if acquired:
            self._tokens[key] = token
        return bool(acquired)

    async def release(self, key: str) -> None:
        token = self._tokens.pop(key, None)
        if token is None:
            return
        await self._redis.eval(
            "if redis.call('get', KEYS[1]) == ARGV[1] then "
            "return redis.call('del', KEYS[1]) else return 0 end",
            1,
            key,
            token,
        )
