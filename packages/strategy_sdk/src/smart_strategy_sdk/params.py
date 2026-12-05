"""Pydantic base for strategy parameters."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class StrategyParams(BaseModel):
    """Flat, immutable parameter model; unknown keys are rejected."""

    model_config = ConfigDict(extra="forbid", frozen=True)
