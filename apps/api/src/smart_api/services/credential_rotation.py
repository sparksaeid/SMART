"""Re-encrypt stored credential envelopes under the active key."""

from __future__ import annotations

from collections import Counter

from smart_core.crypto import CredentialCipher, CredentialEnvelope
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from smart_api.models.account import AccountCredential


async def rotate(session: AsyncSession, cipher: CredentialCipher, *, apply: bool) -> Counter[str]:
    rows = (await session.scalars(select(AccountCredential))).all()
    counts: Counter[str] = Counter()
    for row in rows:
        envelope = CredentialEnvelope.from_dict(row.envelope)
        counts[envelope.key_id] += 1
        if envelope.key_id == cipher.active_key_id:
            continue
        aad = f"account:{row.account_id}"
        plaintext = cipher.decrypt(envelope, aad=aad)
        if apply:
            row.envelope = cipher.encrypt(plaintext, aad=aad).as_dict()
        counts["rewrapped"] += 1
    if apply:
        await session.commit()
    return counts
