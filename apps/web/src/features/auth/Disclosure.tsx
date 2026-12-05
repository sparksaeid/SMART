/** Scroll-to-end risk disclosure with explicit confirmation. */

import { motion } from "framer-motion";
import { ArrowDown } from "lucide-react";
import { useEffect, useRef, useState, type UIEvent } from "react";
import { useTranslation } from "react-i18next";

import { useReducedMotionPreference } from "../../design/motion";
import { Banner } from "../../design/primitives/Banner";
import { Button } from "../../design/primitives/Button";
import { hapticImpact } from "../../lib/telegram";
import type { Consent } from "./types";

export interface DisclosureProps {
  disclosure: Consent;
  accepting: boolean;
  error: string | null;
  onAccept: () => Promise<void>;
}

export function Disclosure({ disclosure, accepting, error, onAccept }: DisclosureProps) {
  const { t } = useTranslation();
  const reduced = useReducedMotionPreference();
  const scrollRef = useRef<HTMLDivElement>(null);
  const [reachedEnd, setReachedEnd] = useState(false);
  const [confirmed, setConfirmed] = useState(false);

  useEffect(() => {
    const element = scrollRef.current;
    if (!element) {
      return;
    }
    setReachedEnd(element.scrollHeight <= element.clientHeight + 8);
    setConfirmed(false);
  }, [disclosure.text]);

  const handleScroll = (event: UIEvent<HTMLDivElement>) => {
    const element = event.currentTarget;
    if (element.scrollTop + element.clientHeight >= element.scrollHeight - 8 && !reachedEnd) {
      setReachedEnd(true);
      hapticImpact("light");
    }
  };

  const body = disclosure.text.replace(/^#[^\n]*\n+/, "").trim();

  return (
    <div className="space-y-4">
      <div
        ref={scrollRef}
        role="region"
        tabIndex={0}
        aria-label={t("auth.disclosureTitle")}
        onScroll={handleScroll}
        className="max-h-[46vh] overflow-y-auto overscroll-contain rounded-input border border-line bg-surface-2 p-4 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
      >
        <p
          dir={disclosure.language === "fa" ? "rtl" : "ltr"}
          className="whitespace-pre-line text-body leading-6 text-ink-2"
        >
          {body}
        </p>
      </div>

      <div className="flex items-center justify-between gap-3 text-caption text-ink-3">
        <span>{t("auth.version", { version: disclosure.version })}</span>
        {!reachedEnd && (
          <motion.span
            initial={reduced ? false : { opacity: 0 }}
            animate={{ opacity: 1 }}
            className="inline-flex items-center gap-1"
          >
            <ArrowDown size={14} aria-hidden />
            {t("auth.scrollHint")}
          </motion.span>
        )}
      </div>

      <label className="flex cursor-pointer items-start gap-3 rounded-input border border-line bg-surface-1 p-3">
        <input
          type="checkbox"
          checked={confirmed}
          disabled={!reachedEnd}
          onChange={(event) => {
            setConfirmed(event.target.checked);
            hapticImpact("light");
          }}
          className="mt-0.5 h-5 w-5 accent-accent disabled:cursor-not-allowed"
        />
        <span className="text-body text-ink-2">{t("auth.confirmLabel")}</span>
      </label>

      {error && (
        <Banner tone="negative" title={t("auth.acceptError")}>
          {t("auth.acceptErrorBody")}
        </Banner>
      )}

      <Button
        fullWidth
        size="lg"
        disabled={!reachedEnd || !confirmed || accepting}
        onClick={() => void onAccept()}
      >
        {accepting ? t("auth.accepting") : t("auth.accept")}
      </Button>
    </div>
  );
}
