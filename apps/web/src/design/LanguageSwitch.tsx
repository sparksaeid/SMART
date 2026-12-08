import { useTranslation } from "react-i18next";

import { cx } from "../lib/cx";
import { setLanguage, type Language } from "../lib/i18n";

export function LanguageSwitch() {
  const { t, i18n } = useTranslation();
  const language: Language = i18n.resolvedLanguage === "fa" ? "fa" : "en";

  return (
    <div
      role="group"
      aria-label={t("language.label")}
      className="inline-flex rounded-full border border-line bg-surface-1 p-1"
    >
      {(["en", "fa"] as const).map((value) => {
        const selected = language === value;
        return (
          <button
            key={value}
            type="button"
            aria-pressed={selected}
            onClick={() => setLanguage(value)}
            className={cx(
              "min-h-11 min-w-11 cursor-pointer rounded-full px-3 text-caption font-semibold transition-colors duration-200",
              selected ? "bg-accent-strong text-white" : "text-ink-3 hover:text-ink-1",
            )}
          >
            {t(value === "en" ? "language.english" : "language.persian")}
          </button>
        );
      })}
    </div>
  );
}
