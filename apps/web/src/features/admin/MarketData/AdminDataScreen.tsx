/** Admin market data coverage, quality, resync and CSV import. */

import { ArrowLeft, Database, RefreshCw, Stethoscope, Upload } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { StateView } from "../../../design/StateView";
import { Badge } from "../../../design/primitives/Badge";
import { Banner } from "../../../design/primitives/Banner";
import { Button } from "../../../design/primitives/Button";
import { Card } from "../../../design/primitives/Card";
import { TextField } from "../../../design/primitives/TextField";
import { ApiError } from "../../../lib/api";
import type { AdminDataClient, CoverageItem, DataQuery, QualityReport } from "./types";

const TIMEFRAMES = ["M1", "M5", "M15", "M30", "H1", "H4", "D1"] as const;

interface AdminDataScreenProps {
  client: AdminDataClient;
  token: string;
}

function localInput(date: Date): string {
  return date.toISOString().slice(0, 16);
}

function defaultRange(): { start: string; end: string } {
  const end = new Date();
  const start = new Date(end);
  start.setUTCDate(start.getUTCDate() - 7);
  return { start: localInput(start), end: localInput(end) };
}

export function AdminDataScreen({ client, token }: AdminDataScreenProps) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [load, setLoad] = useState<"loading" | "ready" | "error" | "forbidden">("loading");
  const [items, setItems] = useState<CoverageItem[]>([]);
  const [generatedAt, setGeneratedAt] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  const [range, setRange] = useState(defaultRange);
  const [symbol, setSymbol] = useState("EURUSD");
  const [timeframe, setTimeframe] = useState("M15");
  const [report, setReport] = useState<QualityReport | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState(false);
  const [busy, setBusy] = useState(false);
  const [csv, setCsv] = useState("");

  useEffect(() => {
    let active = true;
    client
      .coverage(token)
      .then((map) => {
        if (active) {
          setItems(map.items);
          setGeneratedAt(map.generated_at);
          setLoad("ready");
        }
      })
      .catch((reason) => {
        if (active) {
          setLoad(reason instanceof ApiError && reason.status === 403 ? "forbidden" : "error");
        }
      });
    return () => {
      active = false;
    };
  }, [client, reload, token]);

  const query = (): DataQuery | null => {
    if (!range.start || !range.end) {
      return null;
    }
    const start = new Date(range.start);
    const end = new Date(range.end);
    if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime()) || end <= start) {
      return null;
    }
    return {
      symbol: symbol.trim().toUpperCase(),
      timeframe,
      start: start.toISOString(),
      end: end.toISOString(),
    };
  };

  const run = async (action: "quality" | "resync") => {
    const payload = query();
    if (payload === null) {
      setError(true);
      return;
    }
    setBusy(true);
    setError(false);
    setNotice(null);
    try {
      if (action === "quality") {
        const next = await client.quality(token, payload);
        setReport(next);
        setNotice(
          next.ok
            ? t("admin.data.qualityOk", { rows: next.rows })
            : t("admin.data.qualityIssues", { count: next.issues.length }),
        );
      } else {
        const result = await client.resync(token, payload);
        setNotice(
          t("admin.data.resyncDone", {
            written: result.written,
            rows: result.total_rows,
          }),
        );
        setReload((value) => value + 1);
      }
    } catch {
      setError(true);
    } finally {
      setBusy(false);
    }
  };

  const importCsv = async () => {
    if (!csv.trim()) {
      setError(true);
      return;
    }
    setBusy(true);
    setError(false);
    setNotice(null);
    try {
      const result = await client.importCsv(token, symbol.trim().toUpperCase(), timeframe, csv);
      setNotice(t("admin.data.importDone", { rows: result.rows }));
      setCsv("");
      setReload((value) => value + 1);
    } catch {
      setError(true);
    } finally {
      setBusy(false);
    }
  };

  if (load === "loading") {
    return <StateView state="loading" title={t("admin.data.loading")} />;
  }
  if (load === "forbidden") {
    return (
      <StateView
        state="forbidden"
        title={t("admin.data.forbiddenTitle")}
        description={t("admin.data.forbiddenBody")}
      />
    );
  }
  if (load === "error") {
    return (
      <StateView
        state="error"
        title={t("admin.data.errorTitle")}
        description={t("admin.data.errorBody")}
        actionLabel={t("admin.data.retry")}
        onAction={() => {
          setLoad("loading");
          setReload((value) => value + 1);
        }}
      />
    );
  }

  return (
    <div className="mx-auto w-full max-w-5xl space-y-4">
      <Button
        variant="ghost"
        size="sm"
        leadingIcon={<ArrowLeft size={16} className="rtl:-scale-x-100" aria-hidden />}
        onClick={() => navigate(-1)}
      >
        {t("admin.data.back")}
      </Button>

      <header className="space-y-1">
        <div className="flex items-center gap-2">
          <span className="flex h-9 w-9 items-center justify-center rounded-full bg-accent-soft text-accent">
            <Database size={18} aria-hidden />
          </span>
          <h1 className="text-title text-ink-1">{t("admin.data.title")}</h1>
        </div>
        <p className="text-body text-ink-2">{t("admin.data.subtitle")}</p>
        {generatedAt && (
          <p className="text-caption text-ink-3">
            {t("admin.data.generatedAt", {
              at: new Date(generatedAt).toLocaleString(),
            })}
          </p>
        )}
      </header>

      {notice && (
        <Banner tone="info" title={t("admin.data.noticeTitle")}>
          {notice}
        </Banner>
      )}
      {error && (
        <Banner tone="negative" title={t("admin.data.actionError")}>
          {t("admin.data.actionErrorBody")}
        </Banner>
      )}

      <Card className="space-y-3">
        <h2 className="text-headline text-ink-1">{t("admin.data.coverageTitle")}</h2>
        {items.length === 0 ? (
          <p className="py-4 text-center text-body text-ink-3">{t("admin.data.coverageEmpty")}</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] border-collapse text-caption">
              <thead>
                <tr className="text-start text-ink-3">
                  <th className="py-2 text-start">{t("admin.data.symbol")}</th>
                  <th className="py-2 text-start">{t("admin.data.timeframe")}</th>
                  <th className="py-2 text-start">{t("admin.data.range")}</th>
                  <th className="py-2 text-end">{t("admin.data.rows")}</th>
                  <th className="py-2 text-start">{t("admin.data.flags")}</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={`${item.symbol}:${item.timeframe}`} className="border-t border-line">
                    <td className="py-2 font-semibold text-ink-1" dir="ltr">
                      {item.symbol}
                    </td>
                    <td className="py-2 text-ink-2">{item.timeframe}</td>
                    <td className="py-2 text-ink-2" dir="ltr">
                      {item.ranges.length === 0
                        ? "—"
                        : `${item.ranges[0].start.slice(0, 10)} → ${item.ranges.at(-1)?.end.slice(0, 10)}`}
                    </td>
                    <td className="py-2 text-end tabular-nums text-ink-2">{item.rows}</td>
                    <td className="py-2">
                      {item.quality_flags.length === 0 ? (
                        <Badge tone="positive">{t("admin.data.clean")}</Badge>
                      ) : (
                        <Badge tone="warning">{item.quality_flags.join(", ")}</Badge>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Card className="space-y-3">
        <h2 className="text-headline text-ink-1">{t("admin.data.toolsTitle")}</h2>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <TextField
            label={t("admin.data.symbol")}
            value={symbol}
            onChange={setSymbol}
            dir="ltr"
            disabled={busy}
          />
          <label className="space-y-2">
            <span className="block text-body font-medium text-ink-1">
              {t("admin.data.timeframe")}
            </span>
            <select
              className="min-h-11 w-full rounded-input border border-line bg-surface-2 px-3 text-body text-ink-1"
              value={timeframe}
              disabled={busy}
              onChange={(event) => setTimeframe(event.target.value)}
            >
              {TIMEFRAMES.map((value) => (
                <option key={value} value={value}>
                  {value}
                </option>
              ))}
            </select>
          </label>
          <TextField
            label={t("admin.data.start")}
            type="datetime-local"
            value={range.start}
            onChange={(value) => setRange((current) => ({ ...current, start: value }))}
            disabled={busy}
          />
          <TextField
            label={t("admin.data.end")}
            type="datetime-local"
            value={range.end}
            onChange={(value) => setRange((current) => ({ ...current, end: value }))}
            disabled={busy}
          />
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="secondary"
            leadingIcon={<Stethoscope size={16} aria-hidden />}
            disabled={busy}
            onClick={() => void run("quality")}
          >
            {t("admin.data.checkQuality")}
          </Button>
          <Button
            leadingIcon={<RefreshCw size={16} aria-hidden />}
            disabled={busy}
            onClick={() => void run("resync")}
          >
            {t("admin.data.resync")}
          </Button>
        </div>
        {report && (
          <div className="rounded-card bg-surface-2 p-3">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={report.ok ? "positive" : "warning"}>
                {report.ok ? t("admin.data.clean") : t("admin.data.issues")}
              </Badge>
              <span className="text-caption text-ink-2">
                {t("admin.data.qualityRows", { rows: report.rows })}
              </span>
            </div>
            {report.issues.length > 0 && (
              <ul className="mt-2 space-y-1 text-caption text-ink-2" dir="ltr">
                {report.issues.map((issue, index) => (
                  <li key={`${issue.code}-${index}`}>
                    {issue.code}: {issue.start.slice(0, 16)} → {issue.end.slice(0, 16)} (
                    {issue.count})
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </Card>

      <Card className="space-y-3">
        <h2 className="text-headline text-ink-1">{t("admin.data.importTitle")}</h2>
        <p className="text-caption text-ink-3">{t("admin.data.importBody")}</p>
        <label className="block text-body font-medium text-ink-1">
          {t("admin.data.csv")}
          <textarea
            className="mt-2 min-h-32 w-full rounded-input border border-line bg-surface-2 px-3 py-2 font-mono text-caption text-ink-1 outline-none focus:border-accent"
            dir="ltr"
            value={csv}
            disabled={busy}
            onChange={(event) => setCsv(event.target.value)}
            placeholder="open_time,open,high,low,close,tick_volume,spread"
          />
        </label>
        <Button
          variant="secondary"
          leadingIcon={<Upload size={16} aria-hidden />}
          disabled={busy}
          onClick={() => void importCsv()}
        >
          {t("admin.data.importAction")}
        </Button>
      </Card>
    </div>
  );
}
