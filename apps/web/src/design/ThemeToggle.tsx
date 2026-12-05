import { Moon, Sun } from "lucide-react";

import { IconButton } from "./primitives/IconButton";

export interface ThemeToggleProps {
  theme: "dark" | "light";
  onToggle: () => void;
  label: string;
}

export function ThemeToggle({ theme, onToggle, label }: ThemeToggleProps) {
  return (
    <IconButton label={label} onClick={onToggle} variant="secondary">
      {theme === "dark" ? <Sun size={20} aria-hidden /> : <Moon size={20} aria-hidden />}
    </IconButton>
  );
}
