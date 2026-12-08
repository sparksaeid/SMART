"""Envelope encryption for broker credentials.

Each record gets a random 256-bit data key. The data key is wrapped by a key-encryption key
(KEK) derived from the configured master secret and addressed by ``key_id``, so stored envelopes
survive key rotation: keep the old KEK available for reads and make the new id active for writes.
Plaintext never appears in the envelope, logs or exceptions.
"""

from __future__ import annotations

import base64
import binascii
import os
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from smart_core.config import Settings

VERSION = 1
_NONCE_BYTES = 12
_KEY_BYTES = 32
_MASK = "••••"


class CryptoError(RuntimeError):
    """Base error for credential cryptography."""


class InvalidKey(CryptoError):
    """A KEK is missing or has the wrong length."""


class UnknownKeyId(CryptoError):
    """The envelope references a key id this process does not have."""


class EnvelopeError(CryptoError):
    """The stored envelope is malformed or unsupported."""


class DecryptError(CryptoError):
    """The envelope cannot be authenticated with the supplied context."""


@dataclass(frozen=True, slots=True)
class CredentialEnvelope:
    key_id: str
    wrapped_key: str
    key_nonce: str
    nonce: str
    ciphertext: str
    version: int = VERSION

    def as_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "key_id": self.key_id,
            "wrapped_key": self.wrapped_key,
            "key_nonce": self.key_nonce,
            "nonce": self.nonce,
            "ciphertext": self.ciphertext,
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> CredentialEnvelope:
        if payload.get("version") != VERSION:
            raise EnvelopeError("unsupported credential envelope version")
        values: dict[str, str] = {}
        for name in ("key_id", "wrapped_key", "key_nonce", "nonce", "ciphertext"):
            value = payload.get(name)
            if not isinstance(value, str) or not value:
                raise EnvelopeError(f"credential envelope has no {name}")
            values[name] = value
        return cls(
            key_id=values["key_id"],
            wrapped_key=values["wrapped_key"],
            key_nonce=values["key_nonce"],
            nonce=values["nonce"],
            ciphertext=values["ciphertext"],
        )


class CredentialCipher:
    def __init__(self, keys: Mapping[str, bytes], active_key_id: str) -> None:
        if not keys:
            raise InvalidKey("at least one credential key is required")
        checked: dict[str, bytes] = {}
        for key_id, key in keys.items():
            if not key_id:
                raise InvalidKey("credential key id is empty")
            if len(key) != _KEY_BYTES:
                raise InvalidKey(f"credential key {key_id} must be {_KEY_BYTES} bytes")
            checked[key_id] = bytes(key)
        if active_key_id not in checked:
            raise InvalidKey("active credential key id is not configured")
        self._keys = checked
        self._active = active_key_id

    @classmethod
    def from_settings(cls, settings: Settings) -> CredentialCipher:
        keyring = {
            key_id: derive_key(secret, key_id)
            for key_id, secret in settings.credential_keyring.items()
        }
        return cls(keyring, settings.credential_key_id)

    @property
    def active_key_id(self) -> str:
        return self._active

    def encrypt(self, plaintext: str, *, aad: str) -> CredentialEnvelope:
        if not plaintext:
            raise CryptoError("credential plaintext is empty")
        data_key = os.urandom(_KEY_BYTES)
        data_nonce = os.urandom(_NONCE_BYTES)
        ciphertext = AESGCM(data_key).encrypt(
            data_nonce,
            plaintext.encode("utf-8"),
            _aad(aad, "data"),
        )
        key_nonce = os.urandom(_NONCE_BYTES)
        wrapped = AESGCM(self._keys[self._active]).encrypt(
            key_nonce,
            data_key,
            _aad(aad, "wrap"),
        )
        return CredentialEnvelope(
            key_id=self._active,
            wrapped_key=_b64(wrapped),
            key_nonce=_b64(key_nonce),
            nonce=_b64(data_nonce),
            ciphertext=_b64(ciphertext),
        )

    def decrypt(self, envelope: CredentialEnvelope, *, aad: str) -> str:
        kek = self._keys.get(envelope.key_id)
        if kek is None:
            raise UnknownKeyId(f"unknown credential key id: {envelope.key_id}")
        try:
            data_key = AESGCM(kek).decrypt(
                _unb64(envelope.key_nonce),
                _unb64(envelope.wrapped_key),
                _aad(aad, "wrap"),
            )
            plaintext = AESGCM(data_key).decrypt(
                _unb64(envelope.nonce),
                _unb64(envelope.ciphertext),
                _aad(aad, "data"),
            )
        except (InvalidTag, ValueError, binascii.Error) as exc:
            raise DecryptError("credential envelope cannot be decrypted") from exc
        try:
            return plaintext.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise DecryptError("credential plaintext is not UTF-8") from exc


def derive_key(secret: str, key_id: str) -> bytes:
    if not secret:
        raise InvalidKey("credential master key is not configured")
    if not key_id:
        raise InvalidKey("credential key id is empty")
    return HKDF(
        algorithm=SHA256(),
        length=_KEY_BYTES,
        salt=b"smart-credentials-v1",
        info=key_id.encode("utf-8"),
    ).derive(secret.encode("utf-8"))


def mask_secret(value: str | None, visible: int = 4) -> str:
    if not value or len(value) <= visible:
        return _MASK
    return f"{_MASK}{value[-visible:]}"


def _aad(context: str, purpose: str) -> bytes:
    return f"{context}|{purpose}".encode()


def _b64(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
