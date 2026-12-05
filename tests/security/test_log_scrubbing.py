"""Secret scrubbing tests for logs and structured payloads."""

from __future__ import annotations

import pytest
import structlog
from pydantic import SecretStr
from smart_core.logging import configure_logging, get_logger
from smart_core.scrub import REDACTED, redact_text, redact_value, scrub_processor

TELEGRAM_TOKEN = "123456789:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw"
JWT = (
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
    "eyJzdWIiOiIwMWEyNDc3My1jMWVmLTc1ZjItYTg1Zi1hYmM5NzFiOTU4ZjcifQ."
    "signaturepart1234567890"
)
INIT_DATA_HASH = "a" * 64
_PEM_BEGIN = "-----BEGIN RSA " + "PRIVATE KEY-----"
_PEM_END = "-----END RSA " + "PRIVATE KEY-----"
PRIVATE_KEY = f"{_PEM_BEGIN}\nMIIEowIBAAKCAQEA1234567890abcdefghijklmnopqrstuvwxyz\n{_PEM_END}"


def test_redact_text_removes_every_secret_type() -> None:
    samples = [
        TELEGRAM_TOKEN,
        JWT,
        "Bearer abcdefghijklmnop",
        'password="hunter2"',
        "api_key=sk-abcdefghijklmnopqrstuvwx",
        f"query_id=abc&auth_date=1&hash={INIT_DATA_HASH}",
        PRIVATE_KEY,
    ]
    for sample in samples:
        cleaned = redact_text(f"before {sample} after")
        assert "[REDACTED" in cleaned
        assert "hunter2" not in cleaned
        assert TELEGRAM_TOKEN not in cleaned
        assert JWT not in cleaned
        assert INIT_DATA_HASH not in cleaned
        assert "MIIEowIBAAKCAQEA" not in cleaned


def test_normal_text_is_not_redacted() -> None:
    text = "token expired at 12:00; retry the request"
    assert redact_text(text) == text


def test_structured_redaction_uses_sensitive_keys_and_patterns() -> None:
    payload = {
        "password": "hunter2",
        "authorization": "Bearer abcdefghijklmnop",
        "nested": {"api_key": "sk-abcdefghijklmnopqrstuvwx", "note": "token=abc123"},
        "items": [{"secret": "value"}, {"safe": "visible"}],
        "text_hash": "abc123",
    }
    redacted = redact_value(payload)

    assert redacted["password"] == REDACTED
    assert redacted["authorization"] == REDACTED
    assert redacted["nested"]["api_key"] == REDACTED
    assert "abc123" not in redacted["nested"]["note"]
    assert redacted["items"][0]["secret"] == REDACTED
    assert redacted["items"][1]["safe"] == "visible"
    assert redacted["text_hash"] == "abc123"


def test_secret_str_is_always_redacted() -> None:
    assert redact_value({"value": SecretStr("hunter2")})["value"] == REDACTED


def test_processor_scrubs_event_dict() -> None:
    event = {
        "event": "login",
        "token": TELEGRAM_TOKEN,
        "message": f"initData hash={INIT_DATA_HASH}",
        "nested": {"password": "hunter2"},
    }
    scrubbed = scrub_processor(None, "info", event)
    assert scrubbed["token"] == REDACTED
    assert TELEGRAM_TOKEN not in str(scrubbed)
    assert INIT_DATA_HASH not in str(scrubbed)
    assert "hunter2" not in str(scrubbed)


def test_json_logs_and_exceptions_are_scrubbed(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO", json_logs=True)
    try:
        logger = get_logger("scrub-test")
        logger.info(
            "login",
            password="hunter2",
            token=TELEGRAM_TOKEN,
            nested={"init_data": f"hash={INIT_DATA_HASH}"},
        )
        try:
            raise ValueError(f"password=hunter2 token={TELEGRAM_TOKEN}")
        except ValueError:
            logger.exception("failed")
        output = capsys.readouterr().out
    finally:
        structlog.reset_defaults()

    assert "hunter2" not in output
    assert TELEGRAM_TOKEN not in output
    assert INIT_DATA_HASH not in output
    assert REDACTED in output
