/** Deal history filters, infinite scroll and CSV export. */

import { ArrowLeft, Download, ListFilter } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { EmptyState } from "../../design/EmptyState";
import { StateView } from "../../design/StateView";
import { Badge } from "../../design/primitives/Badge";
import { Banner } from "../../design/primitives/Banner";
import { Button } from "../../design/primitives/Button";
import { Card } from "../../design/primitives/Card";
import { ListRow } from "../../design/primitives/ListRow";
import { Select } from "../../design/primitives/Select";
import { TextField } from "../../design/primitives/TextField";
import { formatDateTime, formatNumber } from "../../lib/format";
import type { Deal, HistoryClient, HistoryFilters } from "./types";

type LoadState = "loading" | "error" | "ready";

interface Draft {
  start: string;
  end: string;
  symbol: string;
  side: "" | "buy" | "sell";
  result: "" | "win" | "loss" | "breakeven";
  source: "" | "smart" | "manual" | "unknown";
}

interface HistoryScreenProps {
  client: HistoryClient;
  token: string;
  accountId: string;
}

function isoDate(daysAgo: number): string {
  const value = new Date(Date.now() - daysAgo * 86_400_000);
  return value.toISOString().slice(0, 10);
}

function toFilters(draft: Draft): HistoryFilters {
  return {
    start: draft.start ? `${draft.start}T00:00:00Z` : undefined,
    end: draft.end ? `${draft.end}T23:59:59Z` : undefined,
    symbol: draft.symbol.trim() ? draft.symbol.trim().toUpperCase() : undefined,
    side: draft.side || undefined,
    result: draft.result || undefined,
    source: draft.source || undefined,
  };
}

export function HistoryScreen({ client, token, accountId }: HistoryScreenProps) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const language = i18n.resolvedLanguage === "fa" ? "fa" : "en";
  const [draft, setDraft] = useState<Draft>({
    start: isoDate(29),
    end: isoDate(0),
    symbol: "",
    side: "",
    result: "",
    source: "",
  });
  const [applied, setApplied] = useState<HistoryFilters>(() => toFilters(draft));
  const [state, setState] = useState<LoadState>("loading");
  const [items, setItems] = useState<Deal[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [loadingMore, setLoadingMore] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState(false);
  const sentinel = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    let active = true;
    client
      .list(token, accountId, applied)
      .then((page) => {
        if (active) {
          setItems(page.items);
          setNextCursor(page.next_cursor);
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
  }, [accountId, applied, client, token]);

  const loadMore = useCallback(async () => {
    if (!nextCursor || loadingMore) {
      return;
    }
    setLoadingMore(true);
    try {
      const page = await client.list(token, accountId, { ...applied, cursor: nextCursor });
      setItems((current) => [...current, ...page.items]);
      setNextCursor(page.next_cursor);
    } catch {
      setState("error");
    } finally {
      setLoadingMore(false);
    }
  }, [accountId, applied, client, loadingMore, nextCursor, token]);

  useEffect(() => {
    if (!sentinel.current || !nextCursor || loadingMore) {
      return;
    }
    const observer = new IntersectionObserver((entries) => {
      if (entries[0]?.isIntersecting) {
        void loadMore();
      }
    });
    observer.observe(sentinel.current);
    return () => observer.disconnect();
  }, [loadMore, loadingMore, nextCursor]);

  const apply = () => {
    setState("loading");
    setItems([]);
    setNextCursor(null);
    setApplied(toFilters(draft));
  };

  const exportRows = async () => {
    setExporting(true);
    setExportError(false);
    try {
      const blob = await client.exportCsv(token, accountId, applied);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `account-${accountId}-history.csv`;
      link.click();
      URL.revokeObjectURL(url);
    } catch {
      setExportError(true);
    } finally {
      setExporting(false);
    }
  };

  const sideOptions = [
    { value: "", label: t("history.all") },
    { value: "buy", label: t("history.side.buy") },
    { value: "sell", label: t("history.side.sell") },
  ];
  const resultOptions = [
    { value: "", label: t("history.all") },
    { value: "win", label: t("history.result.win") },
    { value: "loss", label: t("history.result.loss") },
    { value: "breakeven", label: t("history.result.breakeven") },
  ];
  const sourceOptions = [
    { value: "", label: t("history.all") },
    { value: "smart", label: t("history.source.smart") },
    { value: "manual", label: t("history.source.manual") },
    { value: "unknown", label: t("history.source.unknown") },
  ];

  return (
    <div className="space-y-4">
      <Button
        variant="ghost"
        size="sm"
        leadingIcon={<ArrowLeft size={16} aria-hidden />}
        onClick={() => navigate(`/accounts/${accountId}`)}
      >
        {t("accounts.back")}
      </Button>
      <div className="flex items-start justify-between gap-3">
        <div>
          <h1 className="text-title-2 font-semibold text-ink-1">{t("history.title")}</h1>
          <p className="mt-1 text-body text-ink-2">{t("history.subtitle")}</p>
        </div>
        <Button
          size="sm"
          variant="secondary"
          leadingIcon={<Download size={16} aria-hidden />}
          disabled={exporting}
          onClick={() => void exportRows()}
        >
          {exporting ? t("history.exporting") : t("history.export")}
        </Button>
      </div>

      {exportError && (
        <Banner tone="negative" title={t("history.exportErrorTitle")}>
          {t("history.exportErrorBody")}
        </Banner>
      )}

      <Card className="space-y-3 p-4">
        <div className="grid grid-cols-2 gap-3">
          <TextField
            label={t("history.start")}
            value={draft.start}
            onChange={(value) => setDraft((current) => ({ ...current, start: value }))}
            type="date"
          />
          <TextField
            label={t("history.end")}
            value={draft.end}
            onChange={(value) => setDraft((current) => ({ ...current, end: value }))}
            type="date"
          />
        </div>
        <TextField
          label={t("history.symbol")}
          value={draft.symbol}
          onChange={(value) => setDraft((current) => ({ ...current, symbol: value }))}
          dir="ltr"
          placeholder={t("history.symbolPlaceholder")}
        />
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <Select
            label={t("history.sideLabel")}
            value={draft.side}
            options={sideOptions}
            onChange={(value) =>
              setDraft((current) => ({ ...current, side: value as Draft["side"] }))
            }
          />
          <Select
            label={t("history.resultLabel")}
            value={draft.result}
            options={resultOptions}
            onChange={(value) =>
              setDraft((current) => ({ ...current, result: value as Draft["result"] }))
            }
          />
          <Select
            label={t("history.sourceLabel")}
            value={draft.source}
            options={sourceOptions}
            onChange={(value) =>
              setDraft((current) => ({ ...current, source: value as Draft["source"] }))
            }
          />
        </div>
        <Button fullWidth leadingIcon={<ListFilter size={16} aria-hidden />} onClick={apply}>
          {t("history.apply")}
        </Button>
      </Card>

      {state === "loading" ? (
        <StateView state="loading" title={t("history.loading")} />
      ) : state === "error" ? (
        <StateView
          state="error"
          title={t("history.errorTitle")}
          description={t("history.errorBody")}
          actionLabel={t("history.retry")}
          onAction={apply}
        />
      ) : items.length === 0 ? (
        <Card>
          <EmptyState
            icon={<ListFilter strokeWidth={1.25} aria-hidden />}
            title={t("history.emptyTitle")}
            description={t("history.emptyBody")}
          />
        </Card>
      ) : (
        <Card padded={false} className="px-4">
          {items.map((deal) => (
            <ListRow
              key={deal.deal_id}
              title={`${deal.symbol} · ${t(`history.side.${deal.side}`)}`}
              subtitle={`${formatDateTime(new Date(deal.closed_at), language)} · ${t(
                `history.source.${deal.source}`,
              )}`}
              leading={
                <Badge
                  tone={
                    deal.result === "win"
                      ? "positive"
                      : deal.result === "loss"
                        ? "negative"
                        : "neutral"
                  }
                >
                  {t(`history.result.${deal.result}`)}
                </Badge>
              }
              trailing={
                <span
                  dir="ltr"
                  className={
                    Number(deal.profit) >= 0
                      ? "text-body font-semibold text-positive"
                      : "text-body font-semibold text-negative"
                  }
                >
                  {formatNumber(Number(deal.profit), language)}
                </span>
              }
            />
          ))}
          <div ref={sentinel} className="h-1" aria-hidden />
          {nextCursor && (
            <Button
              className="my-3"
              fullWidth
              variant="secondary"
              disabled={loadingMore}
              onClick={() => void loadMore()}
            >
              {loadingMore ? t("history.loadingMore") : t("history.loadMore")}
            </Button>
          )}
        </Card>
      )}
    </div>
  );
}
