import type { KeyboardEvent } from "react";

import { cx } from "../../lib/cx";

export interface TabItem {
  id: string;
  label: string;
}

export interface TabsProps {
  label: string;
  items: TabItem[];
  value: string;
  onChange: (id: string) => void;
  className?: string;
}

export function Tabs({ label, items, value, onChange, className }: TabsProps) {
  const move = (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
    if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") {
      return;
    }
    event.preventDefault();
    const delta = event.key === "ArrowRight" ? 1 : -1;
    const next = items[(index + delta + items.length) % items.length];
    if (next) {
      onChange(next.id);
    }
  };

  return (
    <div
      role="tablist"
      aria-label={label}
      className={cx("inline-flex rounded-full bg-surface-2 p-1", className)}
    >
      {items.map((item, index) => {
        const selected = item.id === value;
        return (
          <button
            key={item.id}
            type="button"
            role="tab"
            aria-selected={selected}
            tabIndex={selected ? 0 : -1}
            onClick={() => onChange(item.id)}
            onKeyDown={(event) => move(event, index)}
            className={cx(
              "min-h-11 min-w-11 cursor-pointer rounded-full px-3 text-caption font-semibold transition-colors duration-200",
              selected ? "bg-surface-1 text-ink-1 shadow-sm" : "text-ink-3 hover:text-ink-2",
            )}
          >
            {item.label}
          </button>
        );
      })}
    </div>
  );
}
