"""JSON Schema exporter tests for strategy params."""

from __future__ import annotations

import json
from typing import Any, Literal

import pytest
from pydantic import BaseModel, Field
from smart_strategy_sdk import SchemaError, StrategyParams, export_params_schema


def i18n(title: str) -> dict[str, Any]:
    return {
        "en": {"title": title, "description": f"{title} description"},
        "fa": {"title": f"{title} fa", "description": f"{title} description fa"},
    }


class DemoParams(StrategyParams):
    fast: int = Field(
        10,
        ge=2,
        le=200,
        json_schema_extra={"ui": "number", "step": 1, "unit": "bars", "i18n": i18n("Fast")},
    )
    risk: float = Field(
        1.0,
        ge=0.1,
        le=5.0,
        json_schema_extra={"ui": "slider", "step": 0.1, "unit": "%", "i18n": i18n("Risk")},
    )
    enabled: bool = Field(
        True,
        json_schema_extra={"ui": "switch", "i18n": i18n("Enabled")},
    )
    mode: Literal["long", "short", "both"] = Field(
        "both",
        json_schema_extra={"ui": "segmented", "i18n": i18n("Mode")},
    )
    symbols: list[str] = Field(
        default_factory=list,
        json_schema_extra={"ui": "chips", "i18n": i18n("Symbols")},
    )
    session: list[str] = Field(
        default_factory=list,
        json_schema_extra={"ui": "time_range", "i18n": i18n("Session")},
    )
    note: str = Field("", json_schema_extra={"ui": "text", "i18n": i18n("Note")})


class MissingUi(StrategyParams):
    value: int = Field(1, ge=0, le=2)


class InvalidUi(StrategyParams):
    value: int = Field(1, json_schema_extra={"ui": "toggle", "i18n": i18n("Value")})


class MissingLanguage(StrategyParams):
    value: int = Field(
        1,
        ge=0,
        le=2,
        json_schema_extra={
            "ui": "number",
            "i18n": {"en": {"title": "Value", "description": "Value"}},
        },
    )


class SliderWithoutBounds(StrategyParams):
    value: float = Field(
        1.0,
        json_schema_extra={"ui": "slider", "i18n": i18n("Value")},
    )


class SelectWithoutEnum(StrategyParams):
    value: int = Field(
        1,
        ge=0,
        le=2,
        json_schema_extra={"ui": "select", "i18n": i18n("Value")},
    )


class Nested(BaseModel):
    value: int = 1


class NestedParams(StrategyParams):
    nested: Nested = Field(
        default_factory=Nested,
        json_schema_extra={"ui": "number", "i18n": i18n("Nested")},
    )


def test_export_adds_ui_hints_and_both_languages() -> None:
    schema = export_params_schema(DemoParams, title="Demo strategy")
    assert schema["title"] == "Demo strategy"
    properties = schema["properties"]
    assert list(properties) == [
        "fast",
        "risk",
        "enabled",
        "mode",
        "symbols",
        "session",
        "note",
    ]

    fast = properties["fast"]
    assert fast["x-ui"] == "number"
    assert fast["x-step"] == 1
    assert fast["x-unit"] == "bars"
    assert fast["x-i18n"]["fa"]["title"] == "Fast fa"
    assert fast["x-i18n"]["en"]["description"] == "Fast description"

    assert properties["risk"]["x-ui"] == "slider"
    assert properties["enabled"]["x-ui"] == "switch"
    assert properties["mode"]["x-ui"] == "segmented"
    assert properties["symbols"]["x-ui"] == "chips"
    assert properties["session"]["x-ui"] == "time_range"
    assert properties["note"]["x-ui"] == "text"
    assert "ui" not in fast
    assert "i18n" not in fast
    json.dumps(schema)


@pytest.mark.parametrize(
    "model",
    [
        MissingUi,
        InvalidUi,
        MissingLanguage,
        SliderWithoutBounds,
        SelectWithoutEnum,
        NestedParams,
    ],
)
def test_invalid_hints_are_rejected(model: type[StrategyParams]) -> None:
    with pytest.raises(SchemaError):
        export_params_schema(model)
