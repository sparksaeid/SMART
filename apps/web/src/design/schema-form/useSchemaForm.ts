import { useCallback, useMemo, useState } from "react";

import type { FieldErrors } from "./validation";
import { changedFields, initialValues, validate } from "./validation";
import type { ParamValue, Params, ParamsSchema, SchemaPreset } from "./types";

export interface UseSchemaFormOptions {
  schema: ParamsSchema;
  initialValues?: Params;
  presets?: SchemaPreset[];
}

export interface SchemaFormState {
  values: Params;
  baseline: Params;
  errors: FieldErrors;
  diff: string[];
  isValid: boolean;
  search: string;
  presets: SchemaPreset[];
  setValue: (name: string, value: ParamValue) => void;
  setSearch: (value: string) => void;
  reset: () => void;
  applyPreset: (preset: SchemaPreset) => void;
}

export function useSchemaForm({
  schema,
  initialValues: overrides,
  presets = [],
}: UseSchemaFormOptions): SchemaFormState {
  const baseline = useMemo(
    () => initialValues(schema, overrides),
    // The caller keeps the initial values stable for the lifetime of the form.
    [schema, overrides],
  );
  const [values, setValues] = useState<Params>(baseline);
  const [search, setSearch] = useState("");
  const errors = useMemo(() => validate(schema, values), [schema, values]);
  const diff = useMemo(() => changedFields(schema, values, baseline), [schema, values, baseline]);

  const setValue = useCallback((name: string, value: ParamValue) => {
    setValues((current) => ({ ...current, [name]: value }));
  }, []);

  const reset = useCallback(() => {
    setValues(baseline);
  }, [baseline]);

  const applyPreset = useCallback(
    (preset: SchemaPreset) => {
      setValues(() => {
        const next: Params = { ...baseline };
        for (const [name, value] of Object.entries(preset.values)) {
          if (value !== undefined) {
            next[name] = value;
          }
        }
        return next;
      });
    },
    [baseline],
  );

  return {
    values,
    baseline,
    errors,
    diff,
    isValid: Object.keys(errors).length === 0,
    search,
    presets,
    setValue,
    setSearch,
    reset,
    applyPreset,
  };
}
