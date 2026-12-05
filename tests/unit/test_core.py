"""Unit tests for the shared core settings, logging and error envelope."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError
from pydantic_settings import SettingsConfigDict
from smart_core.config import Settings
from smart_core.errors import AppError, ErrorCode, ErrorDetail, ErrorResponse
from smart_core.logging import configure_logging, get_logger

STRONG_SECRET = "x" * 32


class IsolatedSettings(Settings):
    """Settings that ignore the developer's .env file during unit tests."""

    model_config = SettingsConfigDict(env_file=None, extra="forbid")


def settings(**overrides: object) -> Settings:
    values: dict[str, object] = {"jwt_secret": STRONG_SECRET}
    values.update(overrides)
    return IsolatedSettings.model_validate(values)


def test_dev_defaults_are_explicit() -> None:
    config = settings()
    assert config.app_env == "dev"
    assert config.live_trading_enabled is True
    assert config.single_user_mode is False
    assert config.admin_ids == frozenset()


def test_short_jwt_secret_is_rejected() -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        IsolatedSettings.model_validate({"jwt_secret": "too-short"})


def test_comma_separated_values_are_parsed() -> None:
    config = settings(
        admin_telegram_ids="1, 2",
        supported_symbols="EURUSD, XAUUSD",
        cors_origins="http://a, http://b",
    )
    assert config.admin_ids == frozenset({1, 2})
    assert config.symbols == ("EURUSD", "XAUUSD")
    assert config.cors_origin_list == ("http://a", "http://b")


def test_production_requires_credential_key() -> None:
    with pytest.raises(ValidationError, match="CREDENTIAL_MASTER_KEY"):
        IsolatedSettings.model_validate({"app_env": "prod", "jwt_secret": STRONG_SECRET})

    config = IsolatedSettings.model_validate(
        {
            "app_env": "prod",
            "jwt_secret": STRONG_SECRET,
            "credential_master_key": "k" * 32,
        }
    )
    assert config.app_env == "prod"


def test_unknown_setting_is_rejected() -> None:
    with pytest.raises(ValidationError):
        IsolatedSettings.model_validate({"jwt_secret": STRONG_SECRET, "unexpected": "value"})


def test_error_envelope_shape() -> None:
    response = ErrorResponse(
        error=ErrorDetail(
            code=ErrorCode.UNAUTHORIZED,
            message="Authentication required",
            request_id="req-1",
        )
    )
    payload = response.model_dump(mode="json")
    assert payload["error"] == {
        "code": "unauthorized",
        "message": "Authentication required",
        "details": None,
        "request_id": "req-1",
    }


def test_app_error_keeps_status_and_details() -> None:
    error = AppError(ErrorCode.NOT_FOUND, "missing", status_code=404, details={"id": "x"})
    assert error.status_code == 404
    assert error.details == {"id": "x"}


def test_logging_emits_json(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO", json_logs=True)
    get_logger("test").info("hello", answer=42)

    output = capsys.readouterr().out.strip().splitlines()
    payload = json.loads(output[-1])
    assert payload["event"] == "hello"
    assert payload["answer"] == 42
    assert payload["level"] == "info"
    assert "timestamp" in payload
