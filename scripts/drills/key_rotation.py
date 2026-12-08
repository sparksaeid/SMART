"""Key-rotation drill: write synthetic credentials with an old key, rotate, verify, clean up."""

from __future__ import annotations

import asyncio
from uuid import uuid4

from smart_api.db import create_engine, create_session_factory
from smart_api.models.account import AccountCredential, BrokerAccount
from smart_api.models.user import User
from smart_api.services.credential_rotation import rotate
from smart_core.config import get_settings
from smart_core.crypto import CredentialCipher, CredentialEnvelope
from sqlalchemy import delete, select

OLD_ID = "drill-old"
NEW_ID = "drill-new"


async def main() -> None:
    settings = get_settings()
    old = CredentialCipher({OLD_ID: b"o" * 32}, OLD_ID)
    new = CredentialCipher({OLD_ID: b"o" * 32, NEW_ID: b"n" * 32}, NEW_ID)
    engine = create_engine(settings)
    user_id = None
    try:
        session_factory = create_session_factory(engine)
        async with session_factory() as session:
            user = User(telegram_id=987654321, username=f"rotation-{uuid4().hex[:8]}")
            session.add(user)
            await session.flush()
            user_id = user.id
            account = BrokerAccount(
                user_id=user.id,
                server="rotation-drill",
                login_masked="••••0000",
                status="connected",
            )
            session.add(account)
            await session.flush()
            aad = f"account:{account.id}"
            session.add_all(
                [
                    AccountCredential(
                        account_id=account.id,
                        kind="login",
                        envelope=old.encrypt("12345678", aad=aad).as_dict(),
                    ),
                    AccountCredential(
                        account_id=account.id,
                        kind="password",
                        envelope=old.encrypt("drill-password", aad=aad).as_dict(),
                    ),
                ]
            )
            await session.commit()

            counts = await rotate(session, new, apply=True)
            rows = (
                await session.scalars(
                    select(AccountCredential).where(AccountCredential.account_id == account.id)
                )
            ).all()
            for row in rows:
                envelope = CredentialEnvelope.from_dict(row.envelope)
                assert envelope.key_id == NEW_ID
                new.decrypt(envelope, aad=aad)
            assert counts["rewrapped"] == 2
            print(f"key rotation: {counts['rewrapped']} envelopes rewrapped to {NEW_ID}")

            await session.execute(
                delete(AccountCredential).where(AccountCredential.account_id == account.id)
            )
            await session.execute(delete(BrokerAccount).where(BrokerAccount.id == account.id))
            await session.execute(delete(User).where(User.id == user.id))
            await session.commit()
            user_id = None
    finally:
        if user_id is not None:
            session_factory = create_session_factory(engine)
            async with session_factory() as cleanup:
                await cleanup.execute(delete(User).where(User.id == user_id))
                await cleanup.commit()
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
