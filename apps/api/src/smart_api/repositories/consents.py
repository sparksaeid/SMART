"""Consent persistence for the current tenant only."""

from __future__ import annotations

from typing import cast

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from smart_api.models.consent import Consent
from smart_api.repositories.base import TenantRepository


class ConsentRepository(TenantRepository):
    model = Consent

    async def get_for_version(self, kind: str, version: str) -> Consent | None:
        statement = select(Consent).where(
            Consent.kind == kind,
            Consent.version == version,
        )
        return cast(Consent | None, await self.session.scalar(self.scoped(statement)))

    async def accept(
        self,
        *,
        kind: str,
        version: str,
        text_hash: str,
        language: str,
    ) -> Consent:
        existing = await self.get_for_version(kind, version)
        if existing is not None:
            return existing

        consent = Consent(
            user_id=self.tenant.user_id,
            kind=kind,
            version=version,
            text_hash=text_hash,
            language=language,
        )
        self.session.add(consent)
        try:
            await self.session.commit()
        except IntegrityError:
            await self.session.rollback()
            existing = await self.get_for_version(kind, version)
            if existing is None:
                raise
            return existing

        await self.session.refresh(consent)
        return consent
