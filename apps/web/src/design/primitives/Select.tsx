import { ChevronDown } from "lucide-react";
import { useId } from "react";

import { cx } from "../../lib/cx";

export interface SelectOption {
  value: string;
  label: string;
}

export interface SelectProps {
  label: string;
  value: string;
  options: SelectOption[];
  onChange: (value: string) => void;
  className?: string;
}

export function Select({ label, value, options, onChange, className }: SelectProps) {
  const id = useId();

  return (
    <div className={cx("space-y-2", className)}>
      <label htmlFor={id} className="text-body font-medium text-ink-1">
        {label}
      </label>
      <div className="relative">
        <select
          id={id}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          className="min-h-11 w-full appearance-none rounded-input border border-line bg-surface-2 px-3 pe-10 text-body text-ink-1 outline-none transition-colors hover:bg-surface-3"
        >
          {options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <ChevronDown
          className="pointer-events-none absolute end-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-3"
          aria-hidden
        />
      </div>
    </div>
  );
}
