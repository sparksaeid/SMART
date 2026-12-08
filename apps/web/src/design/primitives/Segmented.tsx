import { cx } from "../../lib/cx";

export interface SegmentedOption {
  value: string;
  label: string;
}

export interface SegmentedProps {
  label: string;
  options: SegmentedOption[];
  value: string;
  onChange: (value: string) => void;
  className?: string;
}

export function Segmented({ label, options, value, onChange, className }: SegmentedProps) {
  return (
    <div
      role="group"
      aria-label={label}
      className={cx("inline-flex rounded-full bg-surface-2 p-1", className)}
    >
      {options.map((option) => {
        const selected = option.value === value;
        return (
          <button
            key={option.value}
            type="button"
            aria-pressed={selected}
            onClick={() => onChange(option.value)}
            className={cx(
              "inline-flex min-h-11 min-w-11 cursor-pointer items-center justify-center rounded-full px-3 text-caption font-semibold transition-colors duration-200",
              selected ? "bg-surface-1 text-ink-1 shadow-sm" : "text-ink-3 hover:text-ink-2",
            )}
          >
            {option.label}
          </button>
        );
      })}
    </div>
  );
}
