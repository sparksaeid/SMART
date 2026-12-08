# Credential Key Rotation Runbook

Broker credentials use AES-256-GCM envelope encryption. Each envelope records a key id. The active
key encrypts new writes; previous keys stay readable until every envelope is re-wrapped and the old
key is removed.

## 1. Prepare the new key

Generate a high-entropy secret on the host without putting it in shell history:

```bash
umask 077
openssl rand -base64 48 > /etc/smart/credential-key.new
```

Add the old secret to `CREDENTIAL_PREVIOUS_KEYS` and the new values to the Smart env file (mode
600). The format is `old-id:old-secret;older-id:older-secret`.

```dotenv
CREDENTIAL_KEY_ID=2026-12
CREDENTIAL_MASTER_KEY=<contents of credential-key.new>
CREDENTIAL_PREVIOUS_KEYS=2026-06:<old secret>
```

Restart `api` and `worker` so both processes can read old envelopes and write new ones. Do not
remove the old key yet.

## 2. Dry-run and re-wrap

Run from the release directory with the same env file:

```bash
uv run python scripts/rotate_credentials.py
uv run python scripts/rotate_credentials.py --apply
```

The dry-run prints the active key, the count per key id and how many envelopes would be re-wrapped.
`--apply` re-encrypts each envelope with the active key and commits. Run it while no account is being
created or updated; a short maintenance window is acceptable.

Verify that no row still carries an old key id:

```bash
docker exec smart-postgres psql -U smart -d smart -c \
  "select envelope->>'key_id' as key_id, count(*) from account_credentials group by 1 order by 1;"
```

Open one account snapshot and one paper instance to prove decryption still works.

## 3. Retire the old key

Only after the query shows a single active key id:

1. Remove `CREDENTIAL_PREVIOUS_KEYS` from the env file.
2. Restart `api` and `worker`.
3. Delete the old secret file and any temporary copy.
4. Record the rotation date, old/new key ids, row count and verification output in
   `docs/verification/`.

## Drill

The local drill writes synthetic credentials with an old key, re-wraps them and verifies the
plaintext before cleaning up:

```powershell
uv run python scripts/drills/key_rotation.py
uv run python scripts/rotate_credentials.py
uv run python scripts/rotate_credentials.py --apply
```

Expected: `key rotation: 2 envelopes rewrapped to drill-new` and a dry-run/applied report with the
active dev key. The drill uses synthetic values and deletes its user/account rows.

## Rollback

If the re-wrap fails midway, keep the old key in `CREDENTIAL_PREVIOUS_KEYS`; both old and new
envelopes remain readable. Restore the previous key id/secret and restart. Do not delete a key that
still appears in the query. If envelopes are unreadable, restore the last database dump and the
matching key file together.
