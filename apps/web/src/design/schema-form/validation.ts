import type { ParamValue, Params, ParamsSchema, SchemaProperty } from "./types";

export type ValidationCode = "required" | "minimum" | "maximum" | "integer" | "invalid" | "time";

export interface FieldError {
  code: ValidationCode;
  minimum?: number;
  maximum?: number;
}

export type FieldErrors = Record<string, FieldError>;

const TIME = /^([01]\d|2[0-3]):[0-5]\d$/;

export function defaultValue(property: SchemaProperty): ParamValue {
  if (property.default !== undefined) {
    return clone(property.default as ParamValue);
  }
  switch (property["x-ui"]) {
    case "switch":
      return false;
    case "chips":
      return [];
    case "time_range":
      return { start: "08:00", end: "17:00" };
    case "number":
    case "slider":
      return property.minimum ?? 0;
    case "select":
    case "segmented":
      return property.enum?.[0] ?? "";
    default:
      return "";
  }
}

export function initialValues(schema: ParamsSchema, overrides?: Params): Params {
  const values: Params = {};
  for (const [name, property] of Object.entries(schema.properties)) {
    values[name] = defaultValue(property);
  }
  return { ...values, ...(overrides ? clone(overrides) : {}) };
}

export function changedFields(schema: ParamsSchema, values: Params, baseline: Params): string[] {
  return Object.keys(schema.properties).filter((name) => !sameValue(values[name], baseline[name]));
}

export function validate(schema: ParamsSchema, values: Params): FieldErrors {
  const required = new Set(schema.required ?? []);
  const errors: FieldErrors = {};
  for (const [name, property] of Object.entries(schema.properties)) {
    const error = validateField(property, values[name], required.has(name));
    if (error) {
      errors[name] = error;
    }
  }
  return errors;
}

function validateField(
  property: SchemaProperty,
  value: ParamValue | undefined,
  required: boolean,
): FieldError | null {
  if (value === undefined || value === null) {
    return required ? { code: "required" } : null;
  }
  if (property.type === "integer" || property.type === "number") {
    if (typeof value !== "number" || !Number.isFinite(value)) {
      return { code: "invalid" };
    }
    if (property.type === "integer" && !Number.isInteger(value)) {
      return { code: "integer" };
    }
    if (property.minimum !== undefined && value < property.minimum) {
      return { code: "minimum", minimum: property.minimum };
    }
    if (property.maximum !== undefined && value > property.maximum) {
      return { code: "maximum", maximum: property.maximum };
    }
    return null;
  }
  if (property.type === "boolean") {
    return typeof value === "boolean" ? null : { code: "invalid" };
  }
  if (property.type === "array") {
    if (!Array.isArray(value)) {
      return { code: "invalid" };
    }
    if (required && value.length === 0) {
      return { code: "required" };
    }
    const allowed = property.items?.enum;
    return allowed && value.some((item) => !allowed.includes(item)) ? { code: "invalid" } : null;
  }
  if (property["x-ui"] === "time_range") {
    if (typeof value !== "object" || Array.isArray(value)) {
      return { code: "invalid" };
    }
    return TIME.test(value.start) && TIME.test(value.end) ? null : { code: "time" };
  }
  if (typeof value !== "string") {
    return { code: "invalid" };
  }
  if (required && value.trim() === "") {
    return { code: "required" };
  }
  return property.enum && !property.enum.includes(value) ? { code: "invalid" } : null;
}

function clone<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T;
}

function sameValue(left: ParamValue | undefined, right: ParamValue | undefined): boolean {
  return JSON.stringify(left) === JSON.stringify(right);
}
