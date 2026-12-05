"""Export flat Pydantic strategy params to a UI-ready JSON Schema."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

UI_KINDS = frozenset(
    {"number", "slider", "switch", "select", "segmented", "chips", "time_range", "text"}
)
_LANGUAGES = ("en", "fa")
_NUMERIC_TYPES = {"integer", "number"}
_ENUM_KINDS = {"select", "segmented"}


class SchemaError(ValueError):
    """Raised when a parameter hint cannot render a valid form field."""


def _localized_text(prop: dict[str, Any], field: str) -> dict[str, dict[str, str]]:
    i18n = prop.get("i18n")
    if not isinstance(i18n, dict):
        raise SchemaError(f"{field}: i18n hints are required")
    result: dict[str, dict[str, str]] = {}
    for language in _LANGUAGES:
        text = i18n.get(language)
        if not isinstance(text, dict):
            raise SchemaError(f"{field}: missing {language} i18n")
        title = text.get("title")
        description = text.get("description")
        if not isinstance(title, str) or not title.strip():
            raise SchemaError(f"{field}: missing {language} title")
        if not isinstance(description, str) or not description.strip():
            raise SchemaError(f"{field}: missing {language} description")
        result[language] = {"title": title, "description": description}
    return result


def _validate_field(field: str, prop: dict[str, Any]) -> None:
    if "$ref" in prop or prop.get("type") == "object":
        raise SchemaError(f"{field}: nested objects are not supported")
    ui = prop.get("ui")
    if ui not in UI_KINDS:
        raise SchemaError(f"{field}: invalid or missing ui hint")

    field_type = prop.get("type")
    if ui in {"number", "slider"}:
        if field_type not in _NUMERIC_TYPES:
            raise SchemaError(f"{field}: {ui} requires a numeric field")
        if "minimum" not in prop or "maximum" not in prop:
            raise SchemaError(f"{field}: {ui} requires minimum and maximum")
        step = prop.get("step", 1)
        if not isinstance(step, (int, float)) or step <= 0:
            raise SchemaError(f"{field}: step must be positive")
    elif ui == "switch":
        if field_type != "boolean":
            raise SchemaError(f"{field}: switch requires a boolean field")
    elif ui in _ENUM_KINDS:
        if not prop.get("enum"):
            raise SchemaError(f"{field}: {ui} requires enum values")
    elif ui == "chips":
        if field_type != "array" or not isinstance(prop.get("items"), dict):
            raise SchemaError(f"{field}: chips requires an array items schema")
    elif ui == "time_range":
        if field_type != "array":
            raise SchemaError(f"{field}: time_range requires an array field")
    elif ui == "text" and field_type != "string":
        raise SchemaError(f"{field}: text requires a string field")


def export_params_schema(
    params: type[BaseModel],
    *,
    title: str | None = None,
) -> dict[str, Any]:
    schema = params.model_json_schema()
    properties = schema.get("properties")
    if not isinstance(properties, dict) or not properties:
        raise SchemaError("params must have at least one field")

    for field, prop in properties.items():
        if not isinstance(prop, dict):
            raise SchemaError(f"{field}: invalid property schema")
        _validate_field(field, prop)
        prop["x-ui"] = prop.pop("ui")
        prop["x-i18n"] = _localized_text(prop, field)
        prop.pop("i18n", None)
        if "unit" in prop:
            prop["x-unit"] = prop.pop("unit")
        if "step" in prop:
            prop["x-step"] = prop.pop("step")

    if title is not None:
        schema["title"] = title
    return schema
