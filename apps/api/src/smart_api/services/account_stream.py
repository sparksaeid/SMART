"""Account stream provider seam for the positions WebSocket."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from smart_api.schemas.account_stream import AccountUpdate


class AccountStreamProvider(Protocol):
    async def read(self, account_id: UUID) -> AccountUpdate | None: ...


class UnavailableAccountStream:
    async def read(self, account_id: UUID) -> AccountUpdate | None:
        return None
