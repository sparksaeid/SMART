"""Typed application settings loaded from environment variables.

Settings fail fast: there is no insecure default for the JWT secret, and staging/production also
require the credential master key. This keeps a misconfigured deployment from starting silently.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="forbid",
        case_sensitive=False,
    )

    app_env: Literal["dev", "staging", "prod"] = "dev"
    debug: bool = False
    log_level: str = "INFO"

    public_base_url: str = "http://localhost:5173"
    web_origin: str = "http://localhost:5173"
    cors_origins: str = "http://localhost:5173"

    telegram_bot_token: SecretStr = SecretStr("")
    telegram_bot_username: str = ""
    telegram_webapp_url: str = "http://localhost:5173"
    admin_telegram_ids: str = ""

    jwt_secret: SecretStr = SecretStr("")
    jwt_ttl_minutes: int = Field(15, ge=5, le=120)
    initdata_max_age_seconds: int = Field(86_400, ge=60)

    database_url: str = "postgresql+asyncpg://smart:smart@localhost:5432/smart"
    redis_url: str = "redis://localhost:6379/0"
    data_dir: Path = Path("./data")
    log_dir: Path | None = None
    strategies_dir: Path = Path("packages/strategies")
    brokers_config_path: Path = Path("brokers.yaml")
    terminal_prefix_root: Path = Path("/opt/smart/terminals")

    rate_limit_auth_per_minute: int = Field(10, ge=1)
    rate_limit_read_per_minute: int = Field(120, ge=1)
    rate_limit_write_per_minute: int = Field(60, ge=1)
    rate_limit_window_seconds: int = Field(60, ge=1)
    account_validation_per_minute: int = Field(5, ge=1)
    account_stream_interval_seconds: float = Field(0.75, gt=0, le=10)
    account_stream_heartbeat_seconds: float = Field(15.0, gt=0, le=120)
    instance_stream_interval_seconds: float = Field(0.5, gt=0, le=10)

    credential_master_key: SecretStr = SecretStr("")
    credential_key_id: str = "dev-1"
    credential_previous_keys: str = ""

    single_user_mode: bool = False
    live_trading_enabled: bool = True
    min_paper_days: int = Field(7, ge=0)
    max_accounts_per_user: int = Field(3, ge=1)
    max_active_terminals: int = Field(3, ge=1)
    backtest_max_concurrent_per_user: int = Field(2, ge=1)
    backtest_max_years: int = Field(5, ge=1)
    backtest_daily_quota: int = Field(30, ge=1)
    backtest_overflow_policy: Literal["reject", "queue"] = "reject"

    supported_symbols: str = "EURUSD,GBPUSD,USDJPY,AUDUSD,USDCAD,USDCHF,NZDUSD,XAUUSD"
    news_sync_minutes: int = Field(30, ge=5)
    news_provider_url: str = ""

    mt5_data_login: int = 0
    mt5_data_password: SecretStr = SecretStr("")
    mt5_data_server: str = ""
    mt5_data_terminal_path: str = ""
    mt5_data_broker: str = "aron"
    mt5_data_poll_seconds: float = Field(2.0, gt=0, le=60)
    mt5_data_timeout_ms: int = Field(60_000, ge=1_000, le=300_000)
    mt5_server_utc_offset_hours: float = Field(0.0, ge=-12, le=14)
    mt5_bridge_host: str = ""
    mt5_bridge_port: int = 0

    sentry_dsn: str = ""
    metrics_enabled: bool = True
    caddy_domain: str = "app.example.com"

    @property
    def admin_ids(self) -> frozenset[int]:
        values = self.admin_telegram_ids.replace(" ", "").split(",")
        return frozenset(int(value) for value in values if value)

    @property
    def symbols(self) -> tuple[str, ...]:
        return tuple(
            value.strip().upper() for value in self.supported_symbols.split(",") if value.strip()
        )

    @property
    def credential_keyring(self) -> dict[str, str]:
        keys = {self.credential_key_id: self.credential_master_key.get_secret_value()}
        for entry in self.credential_previous_keys.split(";"):
            key_id, separator, secret = entry.partition(":")
            if separator and key_id.strip() and secret:
                keys[key_id.strip()] = secret
        return keys

    @property
    def mt5_data_configured(self) -> bool:
        return bool(
            self.mt5_data_login
            and self.mt5_data_password.get_secret_value()
            and self.mt5_data_server.strip()
        )

    @property
    def mt5_bridge_configured(self) -> bool:
        return bool(self.mt5_bridge_host.strip() and self.mt5_bridge_port > 0)

    @property
    def cors_origin_list(self) -> tuple[str, ...]:
        return tuple(value.strip() for value in self.cors_origins.split(",") if value.strip())

    @model_validator(mode="after")
    def _validate_security(self) -> Self:
        if len(self.jwt_secret.get_secret_value()) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters")
        if (
            self.app_env in {"staging", "prod"}
            and not self.credential_master_key.get_secret_value()
        ):
            raise ValueError(f"CREDENTIAL_MASTER_KEY is required when APP_ENV={self.app_env}")
        if self.single_user_mode and not self.admin_ids:
            raise ValueError("SINGLE_USER_MODE requires at least one ADMIN_TELEGRAM_IDS value")
        return self


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings; tests can call ``get_settings.cache_clear()``."""
    return Settings()
