/** Fetch candles and the first trades page for the price chart. */

import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { Banner } from "../../../design/primitives/Banner";
import { Button } from "../../../design/primitives/Button";
import { Card } from "../../../design/primitives/Card";
import { Skeleton } from "../../../design/Skeleton";
import { formatNumber } from "../../../lib/format";
import type { Language } from "../../../lib/i18n";
import { PriceChart } from "./PriceChart";
import type { CandleDto, ResultClient, TradeDto } from "./types";

interface PriceSectionProps {
  client: ResultClient;
  token: string;
  runId: string;
  language: Language;
}

export function PriceSection({ client, token, runId, language }: PriceSectionProps) {
  const { t } = useTranslation();
  const [candles, setCandles] = useState<CandleDto[]>([]);
  const [trades, setTrades] = useState<TradeDto[]>([]);
  const [total, setTotal] = useState(0);
  const [stride, setStride] = useState(1);
  const [downsampled, setDownsampled] = useState(false);
  const [state, setState] = useState<"loading" | "error" | "ready">("loading");
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let active = true;
    Promise.all([client.candles(token, runId, 300), client.trades(token, runId, 0, 100)])
      .then(([candlePage, tradePage]) => {
        if (active) {
          setCandles(candlePage.candles);
          setTotal(candlePage.total_points);
          setStride(candlePage.stride);
          setDownsampled(candlePage.downsampled);
          setTrades(tradePage.items);
          setState("ready");
        }
      })
      .catch(() => {
        if (active) {
          setState("error");
        }
      });
    return () => {
      active = false;
    };
  }, [client, reload, runId, token]);

  if (state === "loading") {
    return (
      <Card
        className="space-y-3"
        role="status"
        aria-busy="true"
        aria-label={t("backtest.priceLoading")}
      >
        <Skeleton className="h-5 w-32" />
        <Skeleton variant="block" />
      </Card>
    );
  }

  if (state === "error") {
    return (
      <Banner tone="negative" title={t("backtest.priceErrorTitle")}>
        {t("backtest.priceErrorBody")}
        <Button
          variant="secondary"
          size="sm"
          className="mt-2"
          onClick={() => {
            setState("loading");
            setReload((current) => current + 1);
          }}
        >
          {t("backtest.retry")}
        </Button>
      </Banner>
    );
  }

  return (
    <Card className="space-y-3">
      <div>
        <h2 className="text-body font-semibold text-ink-1">{t("backtest.priceTitle")}</h2>
        <p className="text-caption text-ink-3">{t("backtest.priceSubtitle")}</p>
      </div>
      <PriceChart
        candles={candles}
        trades={trades}
        label={t("backtest.priceChartLabel")}
        emptyLabel={t("backtest.priceEmpty")}
        language={language}
      />
      <p className="text-caption text-ink-3">{t("backtest.priceMarkers")}</p>
      {downsampled && (
        <p className="text-caption text-ink-3">
          {t("backtest.priceDownsampled", {
            shown: formatNumber(candles.length, language),
            total: formatNumber(total, language),
            stride: formatNumber(stride, language),
          })}
        </p>
      )}
    </Card>
  );
}
