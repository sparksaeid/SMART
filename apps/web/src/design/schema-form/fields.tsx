import { Minus, Plus } from "lucide-react";
import { useId } from "react";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { cx } from "../../lib/cx";
import { ChipsControl, SegmentedControl, SelectControl, TimeRangeControl } from "./choice-fields";
import type { FieldControlProps } from "./field-utils";
import { describedBy } from "./field-utils";
import { FieldErrorText, FieldShell, ResetButton } from "./FieldShell";
import type { FieldError } from "./validation";
import type { Language, ParamValue, SchemaProperty } from "./types";

export interface SchemaFieldProps {
  name: string;
  property: SchemaProperty;
  value: ParamValue;
  label: string;
  description: string;
  language: Language;
  dirty: boolean;
  error?: FieldError;
  onChange: (value: ParamValue) => void;
  onReset: () => void;
}

export function SchemaField(props: SchemaFieldProps) {
  const id = useId();
  const { t } = useTranslation();
  const { property, value, label, description, language, error } = props;
  const ui = property["x-ui"];
  const described = describedBy(id, description, error);
  const onChange = props.onChange;

  if (ui === "switch") {
    const checked = value === true;
    return (
      <div className="flex min-h-14 items-start justify-between gap-4 px-4 py-4">
        <div className="min-w-0">
          <label id={`${id}-label`} htmlFor={id} className="text-body font-medium text-ink-1">
            {label}
          </label>
          {description && (
            <p id={`${id}-help`} className="mt-0.5 text-caption text-ink-3">
              {description}
            </p>
          )}
          <FieldErrorText id={id} error={error} />
        </div>
        <div className="flex shrink-0 items-center gap-1">
          {props.dirty && (
            <ResetButton
              label={t("schemaForm.resetField", { field: label })}
              onClick={props.onReset}
            />
          )}
          <button
            id={id}
            type="button"
            role="switch"
            aria-checked={checked}
            aria-labelledby={`${id}-label`}
            aria-describedby={described}
            onClick={() => onChange(!checked)}
            className="inline-flex min-h-11 min-w-11 cursor-pointer items-center justify-center"
          >
            <span
              className={cx(
                "flex h-6 w-11 items-center rounded-full p-0.5 transition-colors duration-200",
                checked ? "justify-end bg-accent-strong" : "justify-start bg-surface-3",
              )}
            >
              <span className="h-5 w-5 rounded-full bg-white shadow-sm" />
            </span>
          </button>
        </div>
      </div>
    );
  }

  let control: ReactNode;
  if (ui === "number") {
    control = (
      <NumberControl
        id={id}
        value={value}
        property={property}
        described={described}
        invalid={Boolean(error)}
        label={label}
        onChange={onChange}
      />
    );
  } else if (ui === "slider") {
    control = (
      <SliderControl
        id={id}
        value={value}
        property={property}
        described={described}
        invalid={Boolean(error)}
        onChange={onChange}
      />
    );
  } else if (ui === "select") {
    control = (
      <SelectControl
        id={id}
        value={value}
        property={property}
        language={language}
        described={described}
        invalid={Boolean(error)}
        onChange={onChange}
      />
    );
  } else if (ui === "segmented") {
    control = (
      <SegmentedControl
        id={id}
        value={value}
        property={property}
        language={language}
        described={described}
        onChange={onChange}
      />
    );
  } else if (ui === "chips") {
    control = (
      <ChipsControl
        id={id}
        value={value}
        property={property}
        language={language}
        described={described}
        onChange={onChange}
      />
    );
  } else if (ui === "time_range") {
    control = (
      <TimeRangeControl
        id={id}
        value={value}
        property={property}
        described={described}
        onChange={onChange}
      />
    );
  } else {
    control = (
      <TextControl
        id={id}
        value={value}
        property={property}
        described={described}
        invalid={Boolean(error)}
        onChange={onChange}
      />
    );
  }

  return (
    <FieldShell
      id={id}
      label={label}
      description={description}
      unit={ui === "number" || ui === "slider" ? undefined : property["x-unit"]}
      dirty={props.dirty}
      error={error}
      onReset={props.onReset}
    >
      {control}
    </FieldShell>
  );
}

function NumberControl({
  id,
  value,
  property,
  described,
  invalid,
  label,
  onChange,
}: FieldControlProps & { label: string }) {
  const minimum = property.minimum ?? 0;
  const maximum = property.maximum ?? 100;
  const step = property["x-step"] ?? property.step ?? 1;
  const numeric = typeof value === "number" && Number.isFinite(value) ? value : 0;
  const clamp = (next: number) => Math.min(maximum, Math.max(minimum, Number(next.toFixed(4))));

  return (
    <div className="flex items-center gap-1 rounded-input border border-line bg-surface-2 p-1">
      <button
        type="button"
        aria-label={`${label} −`}
        onClick={() => onChange(clamp(numeric - step))}
        className="inline-flex h-11 w-11 cursor-pointer items-center justify-center rounded-[10px] text-ink-2 transition-colors hover:bg-surface-3"
      >
        <Minus size={16} aria-hidden />
      </button>
      <input
        id={id}
        type="number"
        inputMode="decimal"
        min={minimum}
        max={maximum}
        step={step}
        value={numeric}
        aria-invalid={invalid}
        aria-describedby={described}
        onChange={(event) => {
          const next = Number(event.target.value);
          onChange(Number.isFinite(next) ? next : 0);
        }}
        className="h-11 w-full min-w-0 bg-transparent px-2 text-center text-body font-semibold tabular-nums text-ink-1 outline-none"
      />
      {property["x-unit"] && (
        <span className="pe-2 text-caption text-ink-3">{property["x-unit"]}</span>
      )}
      <button
        type="button"
        aria-label={`${label} +`}
        onClick={() => onChange(clamp(numeric + step))}
        className="inline-flex h-11 w-11 cursor-pointer items-center justify-center rounded-[10px] text-ink-2 transition-colors hover:bg-surface-3"
      >
        <Plus size={16} aria-hidden />
      </button>
    </div>
  );
}

function SliderControl({ id, value, property, described, invalid, onChange }: FieldControlProps) {
  const minimum = property.minimum ?? 0;
  const maximum = property.maximum ?? 100;
  const step = property["x-step"] ?? property.step ?? 1;
  const numeric = typeof value === "number" && Number.isFinite(value) ? value : minimum;

  return (
    <div className="flex items-center gap-3">
      <input
        id={id}
        type="range"
        min={minimum}
        max={maximum}
        step={step}
        value={numeric}
        aria-invalid={invalid}
        aria-describedby={described}
        onChange={(event) => onChange(Number(event.target.value))}
        className="h-11 flex-1 cursor-pointer accent-accent"
      />
      <span className="min-w-16 rounded-full bg-surface-2 px-2.5 py-1 text-center text-caption font-semibold tabular-nums text-ink-2">
        {numeric}
        {property["x-unit"] ? ` ${property["x-unit"]}` : ""}
      </span>
    </div>
  );
}

function TextControl({ id, value, described, invalid, onChange }: FieldControlProps) {
  return (
    <input
      id={id}
      type="text"
      value={typeof value === "string" ? value : ""}
      aria-invalid={invalid}
      aria-describedby={described}
      onChange={(event) => onChange(event.target.value)}
      className="min-h-11 w-full rounded-input border border-line bg-surface-2 px-3 text-body text-ink-1 outline-none transition-colors hover:bg-surface-3"
    />
  );
}
