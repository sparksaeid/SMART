import { useId } from "react";

import { cx } from "../../lib/cx";

export interface TextFieldProps {
  label: string;
  value: string;
  onChange: (value: string) => void;
  type?: "text" | "password" | "number" | "date" | "time" | "datetime-local";
  hint?: string;
  error?: string;
  dir?: "ltr" | "rtl";
  autoComplete?: string;
  inputMode?: "text" | "numeric" | "decimal";
  placeholder?: string;
  disabled?: boolean;
  required?: boolean;
}

export function TextField({
  label,
  value,
  onChange,
  type = "text",
  hint,
  error,
  dir,
  autoComplete,
  inputMode,
  placeholder,
  disabled,
  required,
}: TextFieldProps) {
  const id = useId();
  const describedBy = error ? `${id}-error` : hint ? `${id}-hint` : undefined;

  return (
    <div className="space-y-2">
      <label htmlFor={id} className="text-body font-medium text-ink-1">
        {label}
      </label>
      <input
        id={id}
        type={type}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        dir={dir}
        autoComplete={autoComplete}
        inputMode={inputMode}
        placeholder={placeholder}
        disabled={disabled}
        required={required}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy}
        className={cx(
          "min-h-11 w-full rounded-input border bg-surface-2 px-3 text-body text-ink-1 outline-none transition-colors",
          "placeholder:text-ink-3 hover:bg-surface-3 focus:border-accent focus:bg-surface-1",
          error ? "border-negative" : "border-line",
          disabled && "cursor-not-allowed opacity-60",
        )}
      />
      {error ? (
        <p id={`${id}-error`} role="alert" className="text-caption text-negative">
          {error}
        </p>
      ) : hint ? (
        <p id={`${id}-hint`} className="text-caption text-ink-3">
          {hint}
        </p>
      ) : null}
    </div>
  );
}
