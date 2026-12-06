/** JSON Schema subset produced by the strategy SDK schema exporter. */

export type UiKind =
  "number" | "slider" | "switch" | "select" | "segmented" | "chips" | "time_range" | "text";

export interface LocalizedText {
  title: string;
  description: string;
}

export interface SchemaProperty {
  type?: "integer" | "number" | "string" | "boolean" | "array" | "object";
  title?: string;
  description?: string;
  default?: unknown;
  minimum?: number;
  maximum?: number;
  step?: number;
  enum?: string[];
  items?: { type?: string; enum?: string[] };
  "x-ui": UiKind;
  "x-i18n"?: { en?: LocalizedText; fa?: LocalizedText };
  "x-unit"?: string;
  "x-step"?: number;
  "x-enum-i18n"?: { en?: Record<string, string>; fa?: Record<string, string> };
}

export interface ParamsSchema {
  type?: string;
  properties: Record<string, SchemaProperty>;
  required?: string[];
}

export interface TimeRange {
  start: string;
  end: string;
}

export type ParamValue = number | string | boolean | string[] | TimeRange;
export type Params = Record<string, ParamValue>;

export interface SchemaPreset {
  name: string;
  values: Partial<Params>;
}

export type Language = "en" | "fa";

export function localizedText(property: SchemaProperty, language: Language): LocalizedText {
  const localized = property["x-i18n"]?.[language] ?? property["x-i18n"]?.en;
  return {
    title: localized?.title ?? property.title ?? "",
    description: localized?.description ?? property.description ?? "",
  };
}

export function enumLabel(property: SchemaProperty, value: string, language: Language): string {
  const localized =
    property["x-enum-i18n"]?.[language]?.[value] ?? property["x-enum-i18n"]?.en?.[value];
  if (localized) {
    return localized;
  }
  const words = value.replaceAll("_", " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}
