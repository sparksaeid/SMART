/** Admin platform flags and broadcast composer. */

import { Megaphone, Save, Send } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { StateView } from "../../../design/StateView";
import { Banner } from "../../../design/primitives/Banner";
import { Button } from "../../../design/primitives/Button";
import { Card } from "../../../design/primitives/Card";
import { TextField } from "../../../design/primitives/TextField";
import { ApiError } from "../../../lib/api";
import type { AdminFlagsClient, BroadcastBody, BroadcastPreview, PlatformFlags } from "./types";

interface FlagsScreenProps {
  client: AdminFlagsClient;
  token: string;
}

export function FlagsScreen({ client, token }: FlagsScreenProps) {
  const { t } = useTranslation();
  const [load, setLoad] = useState<"loading" | "ready" | "error" | "forbidden">("loading");
  const [flags, setFlags] = useState<PlatformFlags | null>(null);
  const [form, setForm] = useState({
    live: false,
    risk: "2",
    total: "10",
    daily: "10",
    concurrent: "2",
    years: "5",
    quota: "30",
  });
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  const [broadcast, setBroadcast] = useState({
    title_en: "",
    title_fa: "",
    body_en: "",
    body_fa: "",
  });
  const [preview, setPreview] = useState<BroadcastPreview | null>(null);

  useEffect(() => {
    let active = true;
    client
      .flags(token)
      .then((value) => {
        if (active) {
          setFlags(value);
          setForm({
            live: value.live_trading_enabled,
            risk: String(value.risk_max_risk_percent),
            total: String(value.risk_max_total_open_percent),
            daily: String(value.risk_max_daily_loss_percent),
            concurrent: String(value.backtest_max_concurrent),
            years: String(value.backtest_max_years),
            quota: String(value.backtest_daily_quota),
          });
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
  }, [client, token]);

  const save = async () => {
    setBusy(true);
    setFailed(false);
    try {
      const value = await client.saveFlags(token, {
        live_trading_enabled: form.live,
        risk_max_risk_percent: form.risk,
        risk_max_total_open_percent: form.total,
        risk_max_daily_loss_percent: form.daily,
        backtest_max_concurrent: Number(form.concurrent),
        backtest_max_years: Number(form.years),
        backtest_daily_quota: Number(form.quota),
      });
      setFlags(value);
      setNotice(t("admin.flags.saved"));
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };

  const payload = (): BroadcastBody | null => {
    if (!broadcast.title_en || !broadcast.title_fa || !broadcast.body_en || !broadcast.body_fa) {
      return null;
    }
    return { target: "all", ...broadcast };
  };

  const run = async (action: "preview" | "send") => {
    const body = payload();
    if (body === null) {
      setFailed(true);
      return;
    }
    setBusy(true);
    setFailed(false);
    try {
      if (action === "preview") {
        setPreview(await client.preview(token, body));
      } else {
        const result = await client.broadcast(token, body);
        setNotice(
          t("admin.flags.sent", {
            targeted: result.targeted,
            queued: result.queued,
            deferred: result.deferred,
          }),
        );
        setPreview(null);
      }
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };

  if (load === "loading") {
    return <StateView state="loading" title={t("admin.flags.loading")} />;
  }
  if (load === "forbidden") {
    return (
      <StateView
        state="forbidden"
        title={t("admin.flags.forbiddenTitle")}
        description={t("admin.flags.forbiddenBody")}
      />
    );
  }
  if (load === "error" || flags === null) {
    return (
      <StateView
        state="error"
        title={t("admin.flags.errorTitle")}
        description={t("admin.flags.errorBody")}
      />
    );
  }

  return (
    <div className="space-y-4">
      <header className="space-y-1">
        <h1 className="text-title text-ink-1">{t("admin.flags.title")}</h1>
        <p className="text-body text-ink-2">{t("admin.flags.subtitle")}</p>
      </header>

      {notice && (
        <Banner tone="info" title={t("admin.flags.noticeTitle")}>
          {notice}
        </Banner>
      )}
      {failed && (
        <Banner tone="negative" title={t("admin.flags.actionError")}>
          {t("admin.flags.actionErrorBody")}
        </Banner>
      )}

      <Card className="space-y-3">
        <h2 className="text-headline text-ink-1">{t("admin.flags.limitsTitle")}</h2>
        <label className="flex items-center gap-3 rounded-card bg-surface-2 px-3 py-2">
          <input
            type="checkbox"
            checked={form.live}
            onChange={(event) => setForm((current) => ({ ...current, live: event.target.checked }))}
          />
          <span className="text-body text-ink-1">{t("admin.flags.live")}</span>
        </label>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <TextField
            label={t("admin.flags.risk")}
            type="number"
            value={form.risk}
            onChange={(value) => setForm((current) => ({ ...current, risk: value }))}
          />
          <TextField
            label={t("admin.flags.total")}
            type="number"
            value={form.total}
            onChange={(value) => setForm((current) => ({ ...current, total: value }))}
          />
          <TextField
            label={t("admin.flags.daily")}
            type="number"
            value={form.daily}
            onChange={(value) => setForm((current) => ({ ...current, daily: value }))}
          />
          <TextField
            label={t("admin.flags.concurrent")}
            type="number"
            value={form.concurrent}
            onChange={(value) => setForm((current) => ({ ...current, concurrent: value }))}
          />
          <TextField
            label={t("admin.flags.years")}
            type="number"
            value={form.years}
            onChange={(value) => setForm((current) => ({ ...current, years: value }))}
          />
          <TextField
            label={t("admin.flags.quota")}
            type="number"
            value={form.quota}
            onChange={(value) => setForm((current) => ({ ...current, quota: value }))}
          />
        </div>
        <Button
          leadingIcon={<Save size={16} aria-hidden />}
          disabled={busy}
          onClick={() => void save()}
        >
          {t("admin.flags.save")}
        </Button>
      </Card>

      <Card className="space-y-3">
        <div className="flex items-center gap-2">
          <Megaphone size={18} className="text-accent" aria-hidden />
          <h2 className="text-headline text-ink-1">{t("admin.flags.broadcastTitle")}</h2>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <TextField
            label={t("admin.flags.titleEn")}
            value={broadcast.title_en}
            onChange={(value) => setBroadcast((current) => ({ ...current, title_en: value }))}
          />
          <TextField
            label={t("admin.flags.titleFa")}
            value={broadcast.title_fa}
            onChange={(value) => setBroadcast((current) => ({ ...current, title_fa: value }))}
            dir="rtl"
          />
        </div>
        <label className="block text-body font-medium text-ink-1">
          {t("admin.flags.bodyEn")}
          <textarea
            className="mt-2 min-h-24 w-full rounded-input border border-line bg-surface-2 px-3 py-2 text-body"
            dir="ltr"
            value={broadcast.body_en}
            onChange={(event) =>
              setBroadcast((current) => ({ ...current, body_en: event.target.value }))
            }
          />
        </label>
        <label className="block text-body font-medium text-ink-1">
          {t("admin.flags.bodyFa")}
          <textarea
            className="mt-2 min-h-24 w-full rounded-input border border-line bg-surface-2 px-3 py-2 text-body"
            dir="rtl"
            value={broadcast.body_fa}
            onChange={(event) =>
              setBroadcast((current) => ({ ...current, body_fa: event.target.value }))
            }
          />
        </label>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" disabled={busy} onClick={() => void run("preview")}>
            {t("admin.flags.preview")}
          </Button>
          <Button
            leadingIcon={<Send size={16} aria-hidden />}
            disabled={busy}
            onClick={() => void run("send")}
          >
            {t("admin.flags.send")}
          </Button>
        </div>
        {preview && (
          <div className="space-y-2 rounded-card bg-surface-2 p-3">
            <p className="text-body font-semibold text-ink-1">
              {t("admin.flags.previewCount", { count: preview.targeted })}
            </p>
            <p className="text-body text-ink-2">{preview.title_en}</p>
            <p className="text-body text-ink-2">{preview.body_en}</p>
            <p className="text-caption text-ink-3">
              {preview.sample.map((item) => item.username ?? item.telegram_id).join(", ")}
            </p>
          </div>
        )}
      </Card>
    </div>
  );
}
