import { useTranslation } from "react-i18next";

import { LanguageSwitch } from "../design/LanguageSwitch";
import { Button } from "../design/primitives/Button";
import { Card } from "../design/primitives/Card";
import { formatDate, formatNumber } from "../lib/format";
import type { Language } from "../lib/i18n";
import { useDirection } from "../lib/useDirection";

const SAMPLE_DATE = new Date("2026-12-05T00:00:00Z");

export function App() {
  const { t, i18n } = useTranslation();
  const language: Language = i18n.resolvedLanguage === "fa" ? "fa" : "en";

  useDirection(language);

  return (
    <main className="mx-auto min-h-screen w-full max-w-[430px] px-4 py-6">
      <header className="flex items-center justify-between gap-3">
        <span className="text-title font-bold tracking-tight text-ink-1">Smart</span>
        <LanguageSwitch />
      </header>

      <Card className="mt-6 p-6">
        <p className="text-caption uppercase tracking-wider text-ink-3">
          {t("foundation.eyebrow")}
        </p>
        <h1 className="mt-2 text-large-title text-ink-1">{t("foundation.title")}</h1>
        <p className="mt-3 text-body text-ink-2">{t("foundation.description")}</p>

        <dl className="mt-6 space-y-3">
          <div className="flex items-baseline justify-between gap-4 border-t border-line pt-3">
            <dt className="text-caption text-ink-3">{t("foundation.sampleBalance")}</dt>
            <dd className="text-number-md text-ink-1 tabular-nums" dir="ltr">
              {formatNumber(12_345.67, language)}
            </dd>
          </div>
          <div className="flex items-baseline justify-between gap-4 border-t border-line pt-3">
            <dt className="text-caption text-ink-3">{t("foundation.sampleDate")}</dt>
            <dd className="text-number-md text-ink-1 tabular-nums">
              {formatDate(SAMPLE_DATE, language)}
            </dd>
          </div>
        </dl>

        <p className="mt-6 text-caption text-ink-3">{t("foundation.note")}</p>
        <Button className="mt-6" fullWidth onClick={() => window.location.assign("/design")}>
          {t("foundation.openDesign")}
        </Button>
      </Card>
    </main>
  );
}
