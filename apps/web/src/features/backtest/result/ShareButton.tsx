/** Share action for a finished result card. */

import { Share2 } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "../../../design/primitives/Button";
import type { Language } from "../../../lib/i18n";
import { shareResultImage, type ShareLabels } from "./share";
import type { BacktestSummaryDto } from "./types";

interface ShareButtonProps {
  runId: string;
  summary: BacktestSummaryDto;
  language: Language;
}

export function ShareButton({ runId, summary, language }: ShareButtonProps) {
  const { t } = useTranslation();
  const [state, setState] = useState<"idle" | "working" | "error">("idle");
  const labels: ShareLabels = {
    title: t("backtest.shareTitle"),
    netProfit: t("backtest.netProfit"),
    returnLabel: t("backtest.shareReturn"),
    maxDrawdown: t("backtest.resultMaxDrawdown"),
    winRate: t("backtest.winRate"),
    trades: t("backtest.tradesLabel"),
    finalEquity: t("backtest.resultFinalEquity"),
    footer: t("backtest.shareFooter"),
  };

  return (
    <div className="flex flex-col items-end gap-1">
      <Button
        variant="ghost"
        size="sm"
        disabled={state === "working"}
        leadingIcon={<Share2 size={16} aria-hidden />}
        onClick={async () => {
          setState("working");
          try {
            await shareResultImage({ runId, summary, labels, language });
            setState("idle");
          } catch {
            setState("error");
          }
        }}
      >
        {state === "working" ? t("backtest.sharing") : t("backtest.share")}
      </Button>
      {state === "error" && (
        <p role="alert" className="text-caption text-negative">
          {t("backtest.shareError")}
        </p>
      )}
    </div>
  );
}
