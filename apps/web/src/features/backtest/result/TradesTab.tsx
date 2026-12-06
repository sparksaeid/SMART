/** Paginated trade list for a finished backtest. */

import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { StateView } from "../../../design/StateView";
import { Banner } from "../../../design/primitives/Banner";
import { Button } from "../../../design/primitives/Button";
import { Card } from "../../../design/primitives/Card";
import { ListRow } from "../../../design/primitives/ListRow";
import { Skeleton } from "../../../design/Skeleton";
import { formatDateTime, formatNumber } from "../../../lib/format";
import type { Language } from "../../../lib/i18n";
import { signedMoney, toNumber } from "./metrics";
import type { ResultClient, TradeDto } from "./types";

const PAGE_SIZE = 50;

interface TradesTabProps {
  client: ResultClient;
  token: string;
  runId: string;
  language: Language;
  total: number;
}

export function TradesTab({ client, token, runId, language, total }: TradesTabProps) {
  const { t } = useTranslation();
  const [items, setItems] = useState<TradeDto[]>([]);
  const [totalCount, setTotalCount] = useState(total);
  const [next, setNext] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let active = true;
    client
      .trades(token, runId, 0, PAGE_SIZE)
      .then((page) => {
        if (active) {
          setItems(page.items);
          setTotalCount(page.total);
          setNext(page.next_cursor);
          setLoading(false);
        }
      })
      .catch(() => {
        if (active) {
          setError(true);
          setLoading(false);
        }
      });
    return () => {
      active = false;
    };
  }, [client, reload, runId, token]);

  const retry = () => {
    setLoading(true);
    setError(false);
    setItems([]);
    setNext(null);
    setReload((current) => current + 1);
  };

  const loadMore = async () => {
    if (next === null || loading) {
      return;
    }
    setLoading(true);
    setError(false);
    try {
      const page = await client.trades(token, runId, next, PAGE_SIZE);
      setItems((current) => [...current, ...page.items]);
      setTotalCount(page.total);
      setNext(page.next_cursor);
    } catch {
      setError(true);
    } finally {
      setLoading(false);
    }
  };

  if (loading && items.length === 0) {
    return (
      <Card
        className="space-y-3"
        role="status"
        aria-busy="true"
        aria-label={t("backtest.tradesLoading")}
      >
        <Skeleton className="h-5 w-24" />
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-5/6" />
        <Skeleton className="h-4 w-2/3" />
      </Card>
    );
  }

  if (error && items.length === 0) {
    return (
      <Banner tone="negative" title={t("backtest.tradesErrorTitle")}>
        {t("backtest.tradesErrorBody")}
        <Button variant="secondary" size="sm" className="mt-2" onClick={retry}>
          {t("backtest.retry")}
        </Button>
      </Banner>
    );
  }

  if (items.length === 0) {
    return (
      <StateView
        state="empty"
        title={t("backtest.tradesEmptyTitle")}
        description={t("backtest.tradesEmptyBody")}
      />
    );
  }

  return (
    <div className="space-y-3">
      <Card padded={false} className="px-4">
        {items.map((trade, index) => {
          const pnl = toNumber(trade.pnl);
          const rMultiple = toNumber(trade.r_multiple);
          return (
            <ListRow
              key={`${trade.entry_time}-${index}`}
              title={
                <span dir="ltr">
                  {trade.side === "buy" ? t("backtest.sideBuy") : t("backtest.sideSell")}{" "}
                  {trade.symbol}
                </span>
              }
              subtitle={t("backtest.tradeWindow", {
                entry: formatDateTime(new Date(trade.entry_time), language),
                exit: formatDateTime(new Date(trade.exit_time), language),
              })}
              trailing={
                <span className="block text-end">
                  <span
                    className={`block text-body font-semibold tabular-nums ${
                      pnl !== null && pnl < 0 ? "text-negative" : "text-positive"
                    }`}
                    dir="ltr"
                  >
                    {signedMoney(pnl, language)}
                  </span>
                  {rMultiple !== null && (
                    <span className="block text-caption text-ink-3 tabular-nums" dir="ltr">
                      R {formatNumber(rMultiple, language)}
                    </span>
                  )}
                </span>
              }
            />
          );
        })}
      </Card>

      <p className="text-center text-caption text-ink-3">
        {t("backtest.tradesShown", {
          shown: items.length,
          total: totalCount,
        })}
      </p>

      {error && (
        <Banner tone="negative" title={t("backtest.tradesErrorTitle")}>
          {t("backtest.tradesErrorBody")}
        </Banner>
      )}

      {next !== null && (
        <Button variant="secondary" fullWidth disabled={loading} onClick={loadMore}>
          {loading ? t("backtest.loadingMore") : t("backtest.loadMore")}
        </Button>
      )}
    </div>
  );
}
