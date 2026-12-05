import { useId } from "react";

import { cx } from "../../lib/cx";

export interface NumberStepperProps {
  label: string;
  value: number;
  min: number;
  max: number;
  step?: number;
  unit?: string;
  onChange: (value: number) => void;
  className?: string;
}

export function NumberStepper({
  label,
  value,
  min,
  max,
  step = 1,
  unit,
  onChange,
  className,
}: NumberStepperProps) {
  const id = useId();

  const change = (next: number) => {
    const rounded = Number(next.toFixed(4));
    onChange(Math.min(max, Math.max(min, rounded)));
  };

  return (
    <div className={cx("flex min-h-14 flex-wrap items-center justify-between gap-3", className)}>
      <label htmlFor={id} className="text-body font-medium text-ink-1">
        {label}
      </label>
      <div className="flex items-center gap-1 rounded-input border border-line bg-surface-2 p-1">
        <button
          type="button"
          aria-label={`${label} −`}
          onClick={() => change(value - step)}
          className="inline-flex h-11 w-11 cursor-pointer items-center justify-center rounded-[10px] text-headline text-ink-2 transition-colors hover:bg-surface-3"
        >
          −
        </button>
        <input
          id={id}
          type="number"
          inputMode="decimal"
          min={min}
          max={max}
          step={step}
          value={value}
          onChange={(event) => {
            const next = Number(event.target.value);
            if (Number.isFinite(next)) {
              change(next);
            }
          }}
          className="w-16 bg-transparent text-center text-body font-semibold text-ink-1 tabular-nums outline-none"
        />
        <button
          type="button"
          aria-label={`${label} +`}
          onClick={() => change(value + step)}
          className="inline-flex h-11 w-11 cursor-pointer items-center justify-center rounded-[10px] text-headline text-ink-2 transition-colors hover:bg-surface-3"
        >
          +
        </button>
      </div>
      {unit && <span className="text-caption text-ink-3">{unit}</span>}
    </div>
  );
}
