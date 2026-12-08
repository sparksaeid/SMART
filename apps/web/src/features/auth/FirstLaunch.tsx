/** Three-step first launch: language, product intro, risk disclosure. */

import { motion } from "framer-motion";
import { ArrowLeft, ChartLine, Check, Link2, Sparkles } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { LanguageSwitch } from "../../design/LanguageSwitch";
import { EASE_OUT, useReducedMotionPreference } from "../../design/motion";
import { Button } from "../../design/primitives/Button";
import { Card } from "../../design/primitives/Card";
import { cx } from "../../lib/cx";
import { formatNumber } from "../../lib/format";
import { setLanguage, type Language } from "../../lib/i18n";
import { hapticImpact } from "../../lib/telegram";
import { useDirection } from "../../lib/useDirection";
import { useAuth } from "./AuthContext";
import { AuthBrand } from "./AuthBrand";
import { Disclosure } from "./Disclosure";

const TOTAL_STEPS = 3;
type Step = 1 | 2 | 3;

const LANGUAGES = [
  { value: "en" as const, shortKey: "language.enShort", labelKey: "language.english" },
  { value: "fa" as const, shortKey: "language.faShort", labelKey: "language.persian" },
];

const INTRO = [
  { key: "connect", Icon: Link2 },
  { key: "strategy", Icon: Sparkles },
  { key: "monitor", Icon: ChartLine },
] as const;

function LanguageStep({ language }: { language: Language }) {
  const { t } = useTranslation();

  return (
    <div>
      <h1 className="text-large-title text-ink-1">{t("auth.languageTitle")}</h1>
      <p className="mt-2 text-body text-ink-2">{t("auth.languageBody")}</p>

      <div role="group" aria-label={t("auth.languageTitle")} className="mt-6 space-y-3">
        {LANGUAGES.map((option) => {
          const selected = option.value === language;
          return (
            <button
              key={option.value}
              type="button"
              aria-pressed={selected}
              onClick={() => {
                setLanguage(option.value);
                hapticImpact("light");
              }}
              className={cx(
                "flex min-h-20 w-full items-center gap-3 rounded-card border p-4 text-start transition-colors duration-200",
                selected
                  ? "border-accent bg-accent-soft"
                  : "border-line bg-surface-1 hover:bg-surface-2",
              )}
            >
              <span
                className={cx(
                  "flex h-11 w-11 shrink-0 items-center justify-center rounded-xl text-headline font-bold",
                  selected ? "bg-accent-strong text-white" : "bg-surface-3 text-ink-2",
                )}
              >
                {t(option.shortKey)}
              </span>
              <span className="min-w-0 flex-1 text-body font-semibold text-ink-1">
                {t(option.labelKey)}
              </span>
              {selected && <Check className="shrink-0 text-accent" size={20} aria-hidden />}
            </button>
          );
        })}
      </div>
    </div>
  );
}

function IntroStep({ language }: { language: Language }) {
  const { t } = useTranslation();

  return (
    <div>
      <h1 className="text-large-title text-ink-1">{t("auth.introTitle")}</h1>
      <p className="mt-2 text-body text-ink-2">{t("auth.introBody")}</p>

      <ol className="mt-6 space-y-3">
        {INTRO.map(({ key, Icon }, index) => (
          <li key={key}>
            <Card className="flex items-start gap-3 p-4">
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-accent-soft text-caption font-bold text-accent">
                {formatNumber(index + 1, language)}
              </span>
              <span className="min-w-0 flex-1">
                <span className="flex items-center gap-2 text-headline text-ink-1">
                  <Icon size={17} className="text-accent" aria-hidden />
                  {t(`auth.intro.${key}Title`)}
                </span>
                <span className="mt-1 block text-body text-ink-2">
                  {t(`auth.intro.${key}Body`)}
                </span>
              </span>
            </Card>
          </li>
        ))}
      </ol>
    </div>
  );
}

function DisclosureStep({ language }: { language: Language }) {
  const { t } = useTranslation();
  const auth = useAuth();
  const disclosure = auth.consents[language];

  return (
    <div>
      <h1 className="text-large-title text-ink-1">{t("auth.disclosureTitle")}</h1>
      <p className="mt-2 text-body text-ink-2">{t("auth.disclosureBody")}</p>

      <div className="mt-5">
        {disclosure ? (
          <Disclosure
            key={`${language}-${disclosure.version}`}
            disclosure={disclosure}
            accepting={auth.accepting}
            error={auth.acceptError}
            onAccept={() => auth.accept(language)}
          />
        ) : (
          <Card className="space-y-3">
            <p className="text-body text-ink-2">{t("auth.disclosureMissing")}</p>
            <Button variant="secondary" onClick={auth.retry}>
              {t("auth.retry")}
            </Button>
          </Card>
        )}
      </div>
    </div>
  );
}

export function FirstLaunch() {
  const { t, i18n } = useTranslation();
  const [step, setStep] = useState<Step>(1);
  const reduced = useReducedMotionPreference();
  const language: Language = i18n.resolvedLanguage === "fa" ? "fa" : "en";
  useDirection(language);

  const goNext = () => {
    hapticImpact("light");
    setStep((current) => (current < TOTAL_STEPS ? ((current + 1) as Step) : current));
  };
  const goBack = () => {
    hapticImpact("light");
    setStep((current) => (current > 1 ? ((current - 1) as Step) : current));
  };

  return (
    <div className="mx-auto flex min-h-screen w-full max-w-[430px] flex-col px-4 pb-6 pt-4">
      <header className="flex min-h-10 items-center justify-between gap-3">
        <AuthBrand />
        {step > 1 && <LanguageSwitch />}
      </header>

      <div className="mt-5">
        <div className="flex items-center gap-1.5" aria-hidden>
          {Array.from({ length: TOTAL_STEPS }, (_, index) => (
            <span
              key={index}
              className={cx(
                "h-1.5 flex-1 rounded-full transition-colors duration-300",
                index < step ? "bg-accent" : "bg-surface-3",
              )}
            />
          ))}
        </div>
        <p className="mt-2 text-caption text-ink-3">
          {t("auth.step", {
            current: formatNumber(step, language),
            total: formatNumber(TOTAL_STEPS, language),
          })}
        </p>
      </div>

      <div className="flex-1">
        <motion.div
          key={step}
          initial={reduced ? false : { opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: reduced ? 0 : 0.2, ease: EASE_OUT }}
          className="mt-6"
        >
          {step === 1 && <LanguageStep language={language} />}
          {step === 2 && <IntroStep language={language} />}
          {step === 3 && <DisclosureStep language={language} />}
        </motion.div>
      </div>

      {step < TOTAL_STEPS && (
        <div className="mt-6 flex gap-3">
          {step > 1 && (
            <Button
              variant="secondary"
              size="lg"
              onClick={goBack}
              leadingIcon={<ArrowLeft className="rtl:-scale-x-100" size={18} aria-hidden />}
            >
              {t("auth.back")}
            </Button>
          )}
          <Button fullWidth size="lg" onClick={goNext}>
            {t("auth.continue")}
          </Button>
        </div>
      )}
    </div>
  );
}
