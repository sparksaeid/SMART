"""Strategy catalog and version response models."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class CatalogItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    key: str
    name: str
    description: str
    version: str
    min_engine_version: str
    published_at: datetime


class CatalogResponse(BaseModel):
    items: list[CatalogItem]


class VersionSummary(BaseModel):
    model_config = ConfigDict(frozen=True)

    version: str
    min_engine_version: str
    published_at: datetime


class Changelog(BaseModel):
    model_config = ConfigDict(frozen=True)

    en: str
    fa: str


class VersionDetail(BaseModel):
    model_config = ConfigDict(frozen=True)

    key: str
    name: str
    version: str
    changelog: Changelog
    params_schema: dict[str, Any]
    defaults: dict[str, Any]
    min_engine_version: str
    content_hash: str
    published_at: datetime
    disclaimer: str


class StrategyDetail(BaseModel):
    model_config = ConfigDict(frozen=True)

    key: str
    name: str
    description: str
    versions: list[VersionSummary]
    latest: VersionDetail
