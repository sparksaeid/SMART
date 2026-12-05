import { useEffect } from "react";
import { useTranslation } from "react-i18next";

import { formatDate, formatNumber } from "../lib/format";
import { setLanguage, type Language } from "../lib/i18n";

const SAMPLE_DATE = new Date("2026-12-05T00:00:00Z");

export function App() {
  const { t, i18n } = useTranslation();
  const language: Language = i18n.resolvedLanguage === "fa" ? "fa" : "en";

  useEffect(() => {
    document.documentElement.lang = language;
    document.documentElement.dir = language === "fa" ? "rtl" : "ltr";
  }, [language]);

  return (
    <main className="app-shell">
      <header className="app-header">
        <span className="brand">Smart</span>
        <div className="language-switch" role="group" aria-label={t("language.label")}>
          <button type="button" aria-pressed={language === "en"} onClick={() => setLanguage("en")}>
            English
          </button>
          <button type="button" aria-pressed={language === "fa"} onClick={() => setLanguage("fa")}>
            فارسی
          </button>
        </div>
      </header>

      <section className="intro-card">
        <p className="eyebrow">{t("foundation.eyebrow")}</p>
        <h1>{t("foundation.title")}</h1>
        <p>{t("foundation.description")}</p>

        <dl className="sample-metrics">
          <div>
            <dt>{t("foundation.sampleBalance")}</dt>
            <dd dir="ltr">{formatNumber(12_345.67, language)}</dd>
          </div>
          <div>
            <dt>{t("foundation.sampleDate")}</dt>
            <dd>{formatDate(SAMPLE_DATE, language)}</dd>
          </div>
        </dl>

        <p className="note">{t("foundation.note")}</p>
      </section>
    </main>
  );
}
