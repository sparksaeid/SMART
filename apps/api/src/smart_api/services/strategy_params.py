"""Validate instance params against the published JSON Schema subset."""

from __future__ import annotations

from typing import Any

from smart_core.errors import AppError, ErrorCode


def merge_and_validate(schema: dict[str, Any], params: dict[str, Any]) -> dict[str, Any]:
    properties = schema.get("properties")
    if not isinstance(properties, dict) or not properties:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "The published schema has no parameters",
            status_code=422,
        )
    merged: dict[str, Any] = {}
    for name, property_schema in properties.items():
        if isinstance(property_schema, dict) and "default" in property_schema:
            merged[name] = property_schema["default"]
    merged.update(params)

    errors: dict[str, str] = {}
    for name in schema.get("required", []):
        if name not in merged:
            errors[name] = "required"
    for name, value in merged.items():
        property_schema = properties.get(name)
        if not isinstance(property_schema, dict):
            errors[name] = "unknown"
            continue
        error = _error_for(property_schema, value)
        if error:
            errors[name] = error
    if errors:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "Invalid strategy parameters",
            status_code=422,
            details={"fields": errors},
        )
    return merged


def _error_for(schema: dict[str, Any], value: Any) -> str | None:
    expected = schema.get("type")
    if expected in {"number", "integer"}:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return "type"
        if expected == "integer" and not float(value).is_integer():
            return "integer"
        if "minimum" in schema and value < schema["minimum"]:
            return "minimum"
        if "maximum" in schema and value > schema["maximum"]:
            return "maximum"
        return None
    if expected == "boolean":
        return None if isinstance(value, bool) else "type"
    if expected == "string":
        if not isinstance(value, str):
            return "type"
        enum = schema.get("enum")
        return "enum" if enum and value not in enum else None
    if expected == "array":
        if not isinstance(value, list):
            return "type"
        allowed = (schema.get("items") or {}).get("enum")
        if allowed and any(item not in allowed for item in value):
            return "enum"
        return None
    return None
