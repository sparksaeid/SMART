import { ChevronDown } from "lucide-react";
import { useTranslation } from "react-i18next";

import { cx } from "../../lib/cx";
import { Chip } from "../primitives/Chip";
import type { FieldControlProps } from "./field-utils";
import type { Language, TimeRange } from "./types";
import { enumLabel } from "./types";

interface ChoiceProps extends FieldControlProps {
  language: Language;
}

export function SelectControl({
  id,
  value,
  property,
  language,
  described,
  invalid,
  onChange,
}: ChoiceProps) {
  return (
    <div className="relative">
      <select
        id={id}
        value={typeof value === "string" ? value : ""}
        aria-invalid={invalid}
        aria-describedby={described}
        onChange={(event) => onChange(event.target.value)}
        className="min-h-11 w-full appearance-none rounded-input border border-line bg-surface-2 px-3 pe-10 text-body text-ink-1 outline-none transition-colors hover:bg-surface-3"
      >
        {property.enum?.map((item) => (
          <option key={item} value={item}>
            {enumLabel(property, item, language)}
          </option>
        ))}
      </select>
      <ChevronDown
        className="pointer-events-none absolute end-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-3"
        aria-hidden
      />
    </div>
  );
}

export function SegmentedControl({
  id,
  value,
  property,
  language,
  described,
  onChange,
}: ChoiceProps) {
  return (
    <div
      role="group"
      aria-labelledby={`${id}-label`}
      aria-describedby={described}
      className="inline-flex flex-wrap rounded-full bg-surface-2 p-1"
    >
      {property.enum?.map((item) => {
        const selected = value === item;
        return (
          <button
            key={item}
            type="button"
            aria-pressed={selected}
            onClick={() => onChange(item)}
            className={cx(
              "min-h-11 cursor-pointer rounded-full px-3 text-caption font-semibold transition-colors duration-200",
              selected ? "bg-surface-1 text-ink-1 shadow-sm" : "text-ink-3 hover:text-ink-2",
            )}
          >
            {enumLabel(property, item, language)}
          </button>
        );
      })}
    </div>
  );
}

export function ChipsControl({ id, value, property, language, described, onChange }: ChoiceProps) {
  const selected = Array.isArray(value) ? value : [];
  const toggle = (item: string) => {
    onChange(
      selected.includes(item)
        ? selected.filter((current) => current !== item)
        : [...selected, item],
    );
  };
  return (
    <div
      role="group"
      aria-labelledby={`${id}-label`}
      aria-describedby={described}
      className="flex flex-wrap gap-2"
    >
      {property.items?.enum?.map((item) => (
        <Chip key={item} selected={selected.includes(item)} onClick={() => toggle(item)}>
          {enumLabel(property, item, language)}
        </Chip>
      ))}
    </div>
  );
}

export function TimeRangeControl({ id, value, described, onChange }: FieldControlProps) {
  const { t } = useTranslation();
  const range: TimeRange =
    typeof value === "object" && value !== null && !Array.isArray(value)
      ? value
      : { start: "00:00", end: "00:00" };
  return (
    <div
      role="group"
      aria-labelledby={`${id}-label`}
      aria-describedby={described}
      className="grid grid-cols-2 gap-3"
    >
      <label htmlFor={`${id}-start`} className="space-y-1 text-caption text-ink-3">
        <span>{t("schemaForm.start")}</span>
        <input
          id={`${id}-start`}
          type="time"
          value={range.start}
          onChange={(event) => onChange({ ...range, start: event.target.value })}
          className="min-h-11 w-full rounded-input border border-line bg-surface-2 px-3 text-body text-ink-1"
        />
      </label>
      <label htmlFor={`${id}-end`} className="space-y-1 text-caption text-ink-3">
        <span>{t("schemaForm.end")}</span>
        <input
          id={`${id}-end`}
          type="time"
          value={range.end}
          onChange={(event) => onChange({ ...range, end: event.target.value })}
          className="min-h-11 w-full rounded-input border border-line bg-surface-2 px-3 text-body text-ink-1"
        />
      </label>
    </div>
  );
}
