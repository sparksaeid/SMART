"""Envelope encryption, key ids, masking and context binding."""

from __future__ import annotations

import pytest
from pydantic_settings import SettingsConfigDict
from smart_core.config import Settings
from smart_core.crypto import (
    CredentialCipher,
    CredentialEnvelope,
    DecryptError,
    EnvelopeError,
    InvalidKey,
    UnknownKeyId,
    derive_key,
    mask_secret,
)

KEY_ONE = b"\x01" * 32
KEY_TWO = b"\x02" * 32


class CryptoTestSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="forbid")


def cipher(active: str = "v1") -> CredentialCipher:
    return CredentialCipher({"v1": KEY_ONE, "v2": KEY_TWO}, active)


def test_round_trip_binds_context_and_hides_plaintext() -> None:
    envelope = cipher().encrypt("s3cret-password", aad="account:42")

    assert cipher().decrypt(envelope, aad="account:42") == "s3cret-password"
    assert envelope.key_id == "v1"
    assert envelope.version == 1
    assert "s3cret" not in repr(envelope.as_dict())


def test_each_record_gets_a_fresh_data_key() -> None:
    first = cipher().encrypt("same-password", aad="account:42")
    second = cipher().encrypt("same-password", aad="account:42")

    assert first.ciphertext != second.ciphertext
    assert first.wrapped_key != second.wrapped_key
    assert first.nonce != second.nonce


def test_context_and_tampering_fail_authentication() -> None:
    envelope = cipher().encrypt("s3cret", aad="account:42")

    with pytest.raises(DecryptError):
        cipher().decrypt(envelope, aad="account:43")

    payload = envelope.as_dict()
    replacement = "B" if envelope.ciphertext[0] != "B" else "C"
    payload["ciphertext"] = replacement + envelope.ciphertext[1:]
    tampered = CredentialEnvelope.from_dict(payload)
    with pytest.raises(DecryptError):
        cipher().decrypt(tampered, aad="account:42")


def test_rotation_keeps_old_envelopes_readable() -> None:
    old = cipher("v1").encrypt("old-password", aad="account:42")
    rotated = cipher("v2")

    assert rotated.decrypt(old, aad="account:42") == "old-password"
    assert rotated.encrypt("new-password", aad="account:42").key_id == "v2"
    with pytest.raises(UnknownKeyId):
        CredentialCipher({"v2": KEY_TWO}, "v2").decrypt(old, aad="account:42")


def test_key_validation() -> None:
    with pytest.raises(InvalidKey):
        CredentialCipher({"v1": b"short"}, "v1")
    with pytest.raises(InvalidKey):
        CredentialCipher({"v1": KEY_ONE}, "v2")
    with pytest.raises(InvalidKey):
        CredentialCipher({}, "v1")
    with pytest.raises(InvalidKey):
        derive_key("", "v1")
    assert derive_key("master", "v1") != derive_key("master", "v2")


def test_settings_derivation_reads_the_master_secret() -> None:
    settings = CryptoTestSettings(
        jwt_secret="s" * 32,
        credential_master_key="a-high-entropy-master-secret",
        credential_key_id="k1",
    )
    service = CredentialCipher.from_settings(settings)
    envelope = service.encrypt("broker-secret", aad="account:7")

    assert envelope.key_id == "k1"
    assert (
        CredentialCipher.from_settings(settings).decrypt(envelope, aad="account:7")
        == "broker-secret"
    )

    missing = CryptoTestSettings(
        jwt_secret="s" * 32,
        credential_master_key="",
        credential_key_id="k1",
    )
    with pytest.raises(InvalidKey):
        CredentialCipher.from_settings(missing)


def test_previous_keys_allow_zero_downtime_rotation() -> None:
    old = CryptoTestSettings(
        jwt_secret="s" * 32,
        credential_master_key="old-master-secret",
        credential_key_id="k1",
    )
    envelope = CredentialCipher.from_settings(old).encrypt("broker-secret", aad="account:7")

    rotated = CryptoTestSettings(
        jwt_secret="s" * 32,
        credential_master_key="new-master-secret",
        credential_key_id="k2",
        credential_previous_keys="k1:old-master-secret",
    )
    service = CredentialCipher.from_settings(rotated)

    assert service.decrypt(envelope, aad="account:7") == "broker-secret"
    fresh = service.encrypt("broker-secret", aad="account:7")
    assert fresh.key_id == "k2"


def test_envelope_serialization_and_validation() -> None:
    envelope = cipher().encrypt("s3cret", aad="account:42")
    restored = CredentialEnvelope.from_dict(envelope.as_dict())
    assert restored == envelope

    with pytest.raises(EnvelopeError):
        CredentialEnvelope.from_dict({**envelope.as_dict(), "version": 99})
    with pytest.raises(EnvelopeError):
        CredentialEnvelope.from_dict({**envelope.as_dict(), "ciphertext": ""})


def test_mask_only_reveals_a_short_tail() -> None:
    assert mask_secret("12345678") == "••••5678"
    assert mask_secret("1234") == "••••"
    assert mask_secret("") == "••••"
    assert mask_secret(None) == "••••"
    assert mask_secret("12345678", visible=2) == "••••78"
