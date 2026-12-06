import type { FieldError } from "./validation";
import type { ParamValue, SchemaProperty } from "./types";

export interface FieldControlProps {
  id: string;
  value: ParamValue;
  property: SchemaProperty;
  described?: string;
  invalid?: boolean;
  onChange: (value: ParamValue) => void;
}

export function describedBy(
  id: string,
  description?: string,
  error?: FieldError,
): string | undefined {
  const ids = [description ? `${id}-help` : "", error ? `${id}-error` : ""].filter(Boolean);
  return ids.length > 0 ? ids.join(" ") : undefined;
}
