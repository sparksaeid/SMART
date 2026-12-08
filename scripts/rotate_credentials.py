"""Re-encrypt broker credentials under the active credential key.

Run after adding the old key to CREDENTIAL_PREVIOUS_KEYS and setting the new
CREDENTIAL_KEY_ID / CREDENTIAL_MASTER_KEY. Without --apply it only reports.
"""

from __future__ import annotations

import argparse
import asyncio

from smart_api.db import create_engine, create_session_factory
from smart_api.services.credential_rotation import rotate
from smart_core.config import Settings, get_settings
from smart_core.crypto import CredentialCipher


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="write the new envelopes")
    args = parser.parse_args()

    settings: Settings = get_settings()
    cipher = CredentialCipher.from_settings(settings)
    engine = create_engine(settings)
    try:
        session_factory = create_session_factory(engine)
        async with session_factory() as session:
            counts = await rotate(session, cipher, apply=args.apply)
    finally:
        await engine.dispose()

    mode = "applied" if args.apply else "dry-run"
    rewrapped = counts.pop("rewrapped", 0)
    keys = ", ".join(f"{key}={count}" for key, count in sorted(counts.items())) or "none"
    print(f"{mode}: active={cipher.active_key_id}; envelopes={keys}; rewrapped={rewrapped}")
    if not args.apply and rewrapped:
        print("rerun with --apply to write the rotated envelopes")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
