/** Admin user search and support view. */

import { Search } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { StateView } from "../../../design/StateView";
import { Badge } from "../../../design/primitives/Badge";
import { Banner } from "../../../design/primitives/Banner";
import { Button } from "../../../design/primitives/Button";
import { Card } from "../../../design/primitives/Card";
import { TextField } from "../../../design/primitives/TextField";
import { ApiError } from "../../../lib/api";
import type { AdminUserDetail, AdminUserList, AdminUsersClient } from "./types";

interface UsersScreenProps {
  client: AdminUsersClient;
  token: string;
}

export function UsersScreen({ client, token }: UsersScreenProps) {
  const { t } = useTranslation();
  const [load, setLoad] = useState<"loading" | "ready" | "error" | "forbidden">("loading");
  const [query, setQuery] = useState("");
  const [applied, setApplied] = useState("");
  const [reload, setReload] = useState(0);
  const [list, setList] = useState<AdminUserList | null>(null);
  const [detail, setDetail] = useState<AdminUserDetail | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  const [reason, setReason] = useState("support");
  const [limits, setLimits] = useState({
    max_concurrent: "2",
    max_years: "5",
    daily_quota: "30",
    overflow: "reject",
  });

  useEffect(() => {
    let active = true;
    client
      .list(token, applied)
      .then((value) => {
        if (active) {
          setList(value);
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
  }, [applied, client, reload, token]);

  const open = async (userId: string) => {
    setBusy(true);
    setFailed(false);
    try {
      const value = await client.detail(token, userId);
      setDetail(value);
      setLimits({
        max_concurrent: String(value.limits.max_concurrent),
        max_years: String(value.limits.max_years),
        daily_quota: String(value.limits.daily_quota),
        overflow: value.limits.overflow,
      });
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };

  const act = async (action: "suspend" | "unsuspend" | "limits") => {
    if (detail === null) {
      return;
    }
    setBusy(true);
    setFailed(false);
    setNotice(null);
    try {
      if (action === "suspend") {
        await client.suspend(token, detail.id, reason);
        setNotice(t("admin.users.suspended"));
      } else if (action === "unsuspend") {
        await client.unsuspend(token, detail.id);
        setNotice(t("admin.users.unsuspended"));
      } else {
        const response = await client.updateLimits(token, detail.id, {
          max_concurrent: Number(limits.max_concurrent),
          max_years: Number(limits.max_years),
          daily_quota: Number(limits.daily_quota),
          overflow: limits.overflow as "reject" | "queue",
        });
        setNotice(t("admin.users.limitsSaved"));
        setDetail({ ...detail, limits: response.limits });
      }
      const refreshed = await client.detail(token, detail.id);
      setDetail(refreshed);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };

  if (load === "loading") {
    return <StateView state="loading" title={t("admin.users.loading")} />;
  }
  if (load === "forbidden") {
    return (
      <StateView
        state="forbidden"
        title={t("admin.users.forbiddenTitle")}
        description={t("admin.users.forbiddenBody")}
      />
    );
  }
  if (load === "error" || list === null) {
    return (
      <StateView
        state="error"
        title={t("admin.users.errorTitle")}
        description={t("admin.users.errorBody")}
        actionLabel={t("admin.users.retry")}
        onAction={() => {
          setLoad("loading");
          setReload((value) => value + 1);
        }}
      />
    );
  }

  return (
    <div className="space-y-4">
      <header className="space-y-1">
        <h1 className="text-title text-ink-1">{t("admin.users.title")}</h1>
        <p className="text-body text-ink-2">{t("admin.users.subtitle")}</p>
      </header>

      {notice && (
        <Banner tone="info" title={t("admin.users.noticeTitle")}>
          {notice}
        </Banner>
      )}
      {failed && (
        <Banner tone="negative" title={t("admin.users.actionError")}>
          {t("admin.users.actionErrorBody")}
        </Banner>
      )}

      <Card className="flex flex-wrap items-end gap-2">
        <div className="min-w-56 flex-1">
          <TextField
            label={t("admin.users.search")}
            value={query}
            onChange={setQuery}
            dir="ltr"
            placeholder={t("admin.users.searchHint")}
          />
        </div>
        <Button
          leadingIcon={<Search size={16} aria-hidden />}
          onClick={() => {
            setLoad("loading");
            setApplied(query.trim());
          }}
        >
          {t("admin.users.searchAction")}
        </Button>
      </Card>

      <div className="grid gap-4 lg:grid-cols-[1fr_1.2fr]">
        <Card className="space-y-2">
          <p className="text-caption text-ink-3">{t("admin.users.count", { total: list.total })}</p>
          {list.items.length === 0 ? (
            <p className="py-6 text-center text-body text-ink-3">{t("admin.users.empty")}</p>
          ) : (
            list.items.map((user) => (
              <button
                key={user.id}
                type="button"
                className="flex w-full items-center justify-between gap-2 rounded-card bg-surface-2 px-3 py-2 text-start hover:bg-surface-3"
                onClick={() => void open(user.id)}
              >
                <span>
                  <span className="block text-body font-medium text-ink-1" dir="ltr">
                    {user.username ?? user.telegram_id}
                  </span>
                  <span className="block text-caption text-ink-3" dir="ltr">
                    {user.telegram_id}
                  </span>
                </span>
                <Badge tone={user.status === "active" ? "positive" : "warning"}>
                  {t(`admin.users.status.${user.status}`)}
                </Badge>
              </button>
            ))
          )}
        </Card>

        {detail && (
          <Card className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-headline text-ink-1" dir="ltr">
                {detail.username ?? detail.telegram_id}
              </h2>
              <Badge tone={detail.status === "active" ? "positive" : "warning"}>
                {t(`admin.users.status.${detail.status}`)}
              </Badge>
            </div>
            <dl className="grid gap-2 text-caption sm:grid-cols-2">
              <Row label={t("admin.users.language")} value={detail.language} />
              <Row label={t("admin.users.timezone")} value={detail.timezone} />
              <Row label={t("admin.users.plan")} value={detail.plan} />
              <Row label={t("admin.users.backtests")} value={String(detail.backtest_count)} />
            </dl>

            <div className="space-y-2">
              <p className="text-body font-medium text-ink-1">{t("admin.users.instances")}</p>
              {detail.instances.length === 0 ? (
                <p className="text-caption text-ink-3">{t("admin.users.noInstances")}</p>
              ) : (
                detail.instances.map((instance) => (
                  <div
                    key={instance.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-card bg-surface-2 px-3 py-2 text-caption"
                  >
                    <span className="text-ink-1">{instance.name}</span>
                    <span className="text-ink-3" dir="ltr">
                      {instance.strategy_key} v{instance.version} · {instance.mode}/
                      {instance.paper_status}
                    </span>
                  </div>
                ))
              )}
            </div>

            <div className="space-y-2">
              <p className="text-body font-medium text-ink-1">{t("admin.users.limits")}</p>
              <div className="grid gap-2 sm:grid-cols-2">
                <TextField
                  label={t("admin.users.maxConcurrent")}
                  type="number"
                  value={limits.max_concurrent}
                  onChange={(value) =>
                    setLimits((current) => ({ ...current, max_concurrent: value }))
                  }
                />
                <TextField
                  label={t("admin.users.maxYears")}
                  type="number"
                  value={limits.max_years}
                  onChange={(value) => setLimits((current) => ({ ...current, max_years: value }))}
                />
                <TextField
                  label={t("admin.users.dailyQuota")}
                  type="number"
                  value={limits.daily_quota}
                  onChange={(value) => setLimits((current) => ({ ...current, daily_quota: value }))}
                />
                <label className="space-y-2">
                  <span className="block text-body font-medium text-ink-1">
                    {t("admin.users.overflow")}
                  </span>
                  <select
                    className="min-h-11 w-full rounded-input border border-line bg-surface-2 px-3 text-body text-ink-1"
                    value={limits.overflow}
                    onChange={(event) =>
                      setLimits((current) => ({ ...current, overflow: event.target.value }))
                    }
                  >
                    <option value="reject">{t("admin.users.overflowReject")}</option>
                    <option value="queue">{t("admin.users.overflowQueue")}</option>
                  </select>
                </label>
              </div>
              <Button disabled={busy} onClick={() => void act("limits")}>
                {t("admin.users.saveLimits")}
              </Button>
            </div>

            <div className="flex flex-wrap items-end gap-2 border-t border-line pt-3">
              <TextField label={t("admin.users.reason")} value={reason} onChange={setReason} />
              {detail.status === "active" ? (
                <Button variant="danger" disabled={busy} onClick={() => void act("suspend")}>
                  {t("admin.users.suspend")}
                </Button>
              ) : (
                <Button disabled={busy} onClick={() => void act("unsuspend")}>
                  {t("admin.users.unsuspend")}
                </Button>
              )}
            </div>
          </Card>
        )}
      </div>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-2 rounded-card bg-surface-2 px-3 py-2">
      <dt className="text-ink-3">{label}</dt>
      <dd className="font-medium text-ink-1" dir="ltr">
        {value}
      </dd>
    </div>
  );
}
