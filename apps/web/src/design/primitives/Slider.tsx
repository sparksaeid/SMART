import { useId } from "react";

import { cx } from "../../lib/cx";

export interface SliderProps {
  label: string;
  value: number;
  min: number;
  max: number;
  step?: number;
  unit?: string;
  onChange: (value: number) => void;
  className?: string;
}

export function Slider({
  label,
  value,
  min,
  max,
  step = 1,
  unit,
  onChange,
  className,
}: SliderProps) {
  const id = useId();

  return (
    <div className={cx("space-y-2", className)}>
      <div className="flex items-center justify-between gap-3">
        <label htmlFor={id} className="text-body font-medium text-ink-1">
          {label}
        </label>
        <span className="rounded-full bg-surface-2 px-2.5 py-1 text-caption font-semibold text-ink-2 tabular-nums">
          {value}
          {unit ? ` ${unit}` : ""}
        </span>
      </div>
      <input
        id={id}
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(event) => onChange(Number(event.target.value))}
        className="h-11 w-full cursor-pointer accent-accent"
      />
    </div>
  );
}
