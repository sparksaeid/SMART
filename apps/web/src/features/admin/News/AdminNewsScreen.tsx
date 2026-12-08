/** Admin news provider health, manual sync and CSV import. */

import { ArrowLeft, Newspaper, RefreshCw, Upload } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { StateView } from "../../../design/StateView";
import { Badge } from "../../../design/primitives/Badge";
import { Banner } from "../../../design/primitives/Banner";
import { Button } from "../../../design/primitives/Button";
import { Card } from "../../../design/primitives/Card";
import { ApiError } from "../../../lib/api";
import type { AdminNewsClient, AdminNewsHealth } from "./types";

interface AdminNewsScreenProps {
  client: AdminNewsClient;
  token: string;
}

type LoadState = "loading" | "ready" | "error" | "forbidden";

export function AdminNewsScreen({ client, token }: AdminNewsScreenProps) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [load, setLoad] = useState<LoadState>("loading");
  const [health, setHealth] = useState<AdminNewsHealth | null>(null);
  const [reload, setReload] = useState(0);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  const [csv, setCsv] = useState("");

  useEffect(() => {
    let active = true;
    client
      .health(token)
      .then((value) => {
        if (active) {
          setHealth(value);
          setLoad("ready");
        }
      })
      .catch((error) => {
        if (active) {
          setLoad(error instanceof ApiError && error.status === 403 ? "forbidden" : "error");
        }
      });
    return () => {
      active = false;
    };
  }, [client, reload, token]);

  const sync = async () => {
    setBusy(true);
    setFailed(false);
    setNotice(null);
    try {
      const result = await client.sync(token);
      setNotice(
        result.status === "healthy"
          ? t("admin.news.syncDone", {
              inserted: result.inserted,
              updated: result.updated,
              unchanged: result.unchanged,
            })
          : t("admin.news.syncDegraded"),
      );
      setReload((value) => value + 1);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };

  const importCsv = async () => {
    if (!csv.trim()) {
      setFailed(true);
      return;
    }
    setBusy(true);
    setFailed(false);
    setNotice(null);
    try {
      const result = await client.importCsv(token, csv);
      setNotice(t("admin.news.importDone", { rows: result.rows, inserted: result.inserted }));
      setCsv("");
      setReload((value) => value + 1);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };

  if (load === "loading") {
    return <StateView state="loading" title={t("admin.news.loading")} />;
  }
  if (load === "forbidden") {
    return (
      <StateView
        state="forbidden"
        title={t("admin.news.forbiddenTitle")}
        description={t("admin.news.forbiddenBody")}
      />
    );
  }
  if (load === "error" || health === null) {
    return (
      <StateView
        state="error"
        title={t("admin.news.errorTitle")}
        description={t("admin.news.errorBody")}
        actionLabel={t("admin.news.retry")}
        onAction={() => {
          setLoad("loading");
          setReload((value) => value + 1);
        }}
      />
    );
  }

  const tone =
    health.status === "healthy" ? "positive" : health.status === "stale" ? "warning" : "negative";

  return (
    <div className="mx-auto w-full max-w-4xl space-y-4">
      <Button
        variant="ghost"
        size="sm"
        leadingIcon={<ArrowLeft size={16} className="rtl:-scale-x-100" aria-hidden />}
        onClick={() => navigate(-1)}
      >
        {t("admin.news.back")}
      </Button>

      <header className="space-y-1">
        <div className="flex items-center gap-2">
          <span className="flex h-9 w-9 items-center justify-center rounded-full bg-accent-soft text-accent">
            <Newspaper size={18} aria-hidden />
          </span>
          <h1 className="text-title text-ink-1">{t("admin.news.title")}</h1>
        </div>
        <p className="text-body text-ink-2">{t("admin.news.subtitle")}</p>
      </header>

      {notice && (
        <Banner tone="info" title={t("admin.news.noticeTitle")}>
          {notice}
        </Banner>
      )}
      {failed && (
        <Banner tone="negative" title={t("admin.news.actionError")}>
          {t("admin.news.actionErrorBody")}
        </Banner>
      )}

      <Card className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-headline text-ink-1">{t("admin.news.healthTitle")}</h2>
          <Badge tone={tone}>{t(`admin.news.status.${health.status}`)}</Badge>
        </div>
        <dl className="grid gap-2 text-caption sm:grid-cols-2">
          <Row label={t("admin.news.provider")} value={health.provider} />
          <Row label={t("admin.news.events")} value={String(health.event_count)} />
          <Row label={t("admin.news.lastAttempt")} value={format(health.last_attempt_at)} />
          <Row label={t("admin.news.lastSuccess")} value={format(health.last_success_at)} />
        </dl>
        {health.last_error && (
          <Banner tone="negative" title={t("admin.news.lastError")}>
            <span dir="ltr">{health.last_error}</span>
          </Banner>
        )}
        <Button
          leadingIcon={<RefreshCw size={16} aria-hidden />}
          disabled={busy}
          onClick={() => void sync()}
        >
          {t("admin.news.sync")}
        </Button>
      </Card>

      <Card className="space-y-3">
        <h2 className="text-headline text-ink-1">{t("admin.news.importTitle")}</h2>
        <p className="text-caption text-ink-3">{t("admin.news.importBody")}</p>
        <label className="block text-body font-medium text-ink-1">
          {t("admin.news.csv")}
          <textarea
            className="mt-2 min-h-32 w-full rounded-input border border-line bg-surface-2 px-3 py-2 font-mono text-caption text-ink-1 outline-none focus:border-accent"
            dir="ltr"
            value={csv}
            disabled={busy}
            onChange={(event) => setCsv(event.target.value)}
            placeholder="time,currency,impact,title,forecast,previous,actual"
          />
        </label>
        <Button
          variant="secondary"
          leadingIcon={<Upload size={16} aria-hidden />}
          disabled={busy}
          onClick={() => void importCsv()}
        >
          {t("admin.news.importAction")}
        </Button>
      </Card>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-3 rounded-card bg-surface-2 px-3 py-2">
      <dt className="text-ink-3">{label}</dt>
      <dd className="font-medium text-ink-1" dir="ltr">
        {value}
      </dd>
    </div>
  );
}

function format(value: string | null): string {
  return value ? new Date(value).toLocaleString() : "—";
}
