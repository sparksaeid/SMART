/** Admin structured log and audit viewer. */

import { ArrowLeft, ScrollText, Search } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { StateView } from "../../../design/StateView";
import { Badge } from "../../../design/primitives/Badge";
import { Button } from "../../../design/primitives/Button";
import { Card } from "../../../design/primitives/Card";
import { TextField } from "../../../design/primitives/TextField";
import { ApiError } from "../../../lib/api";
import type { AdminLogsClient, AuditFilters, AuditPage, LogFilters, LogPage } from "./types";

interface AdminLogsScreenProps {
  client: AdminLogsClient;
  token: string;
}

type Tab = "logs" | "audit";
type LoadState = "loading" | "ready" | "error" | "forbidden";

const PAGE_SIZE = 50;
const LEVELS = ["", "DEBUG", "INFO", "WARNING", "ERROR"];

export function AdminLogsScreen({ client, token }: AdminLogsScreenProps) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [tab, setTab] = useState<Tab>("logs");
  const [load, setLoad] = useState<LoadState>("loading");
  const [logs, setLogs] = useState<LogPage | null>(null);
  const [audit, setAudit] = useState<AuditPage | null>(null);
  const [offset, setOffset] = useState(0);
  const [reload, setReload] = useState(0);
  const [requestId, setRequestId] = useState("");
  const [userId, setUserId] = useState("");
  const [level, setLevel] = useState("");
  const [query, setQuery] = useState("");
  const [actorId, setActorId] = useState("");
  const [action, setAction] = useState("");
  const [entity, setEntity] = useState("");
  const [applied, setApplied] = useState<Record<string, string>>({});

  useEffect(() => {
    let active = true;
    const call =
      tab === "logs"
        ? client.logs(token, {
            ...(applied as LogFilters),
            limit: PAGE_SIZE,
            offset,
          })
        : client.audit(token, {
            ...(applied as AuditFilters),
            limit: PAGE_SIZE,
            offset,
          });
    call
      .then((page) => {
        if (active) {
          if (tab === "logs") {
            setLogs(page as LogPage);
          } else {
            setAudit(page as AuditPage);
          }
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
  }, [applied, client, offset, reload, tab, token]);

  const search = () => {
    const next: Record<string, string> = { request_id: requestId.trim() };
    if (tab === "logs") {
      next.user_id = userId.trim();
      next.level = level;
      next.q = query.trim();
    } else {
      next.actor_id = actorId.trim();
      next.action = action.trim();
      next.entity = entity.trim();
    }
    setOffset(0);
    setApplied(next);
    setLoad("loading");
    setReload((value) => value + 1);
  };

  const page = tab === "logs" ? logs : audit;
  const total = page?.total ?? 0;

  return (
    <div className="mx-auto w-full max-w-5xl space-y-4">
      <Button
        variant="ghost"
        size="sm"
        leadingIcon={<ArrowLeft size={16} className="rtl:-scale-x-100" aria-hidden />}
        onClick={() => navigate(-1)}
      >
        {t("admin.logs.back")}
      </Button>

      <header className="space-y-1">
        <div className="flex items-center gap-2">
          <span className="flex h-9 w-9 items-center justify-center rounded-full bg-accent-soft text-accent">
            <ScrollText size={18} aria-hidden />
          </span>
          <h1 className="text-title text-ink-1">{t("admin.logs.title")}</h1>
        </div>
        <p className="text-body text-ink-2">{t("admin.logs.subtitle")}</p>
      </header>

      <div className="flex gap-2" role="tablist" aria-label={t("admin.logs.title")}>
        {(["logs", "audit"] as const).map((value) => (
          <Button
            key={value}
            size="sm"
            variant={tab === value ? "primary" : "secondary"}
            role="tab"
            aria-selected={tab === value}
            onClick={() => {
              setTab(value);
              setOffset(0);
              setLoad("loading");
            }}
          >
            {t(`admin.logs.tabs.${value}`)}
          </Button>
        ))}
      </div>

      <Card className="space-y-3">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <TextField
            label={t("admin.logs.requestId")}
            value={requestId}
            onChange={setRequestId}
            dir="ltr"
          />
          {tab === "logs" ? (
            <>
              <TextField
                label={t("admin.logs.userId")}
                value={userId}
                onChange={setUserId}
                dir="ltr"
              />
              <label className="space-y-2">
                <span className="block text-body font-medium text-ink-1">
                  {t("admin.logs.level")}
                </span>
                <select
                  className="min-h-11 w-full rounded-input border border-line bg-surface-2 px-3 text-body text-ink-1"
                  value={level}
                  onChange={(event) => setLevel(event.target.value)}
                >
                  {LEVELS.map((value) => (
                    <option key={value || "all"} value={value}>
                      {value || t("admin.logs.allLevels")}
                    </option>
                  ))}
                </select>
              </label>
              <TextField label={t("admin.logs.text")} value={query} onChange={setQuery} />
            </>
          ) : (
            <>
              <TextField
                label={t("admin.logs.actorId")}
                value={actorId}
                onChange={setActorId}
                dir="ltr"
              />
              <TextField
                label={t("admin.logs.action")}
                value={action}
                onChange={setAction}
                dir="ltr"
              />
              <TextField
                label={t("admin.logs.entity")}
                value={entity}
                onChange={setEntity}
                dir="ltr"
              />
            </>
          )}
        </div>
        <Button leadingIcon={<Search size={16} aria-hidden />} onClick={search}>
          {t("admin.logs.search")}
        </Button>
      </Card>

      {load === "loading" && <StateView state="loading" title={t("admin.logs.loading")} />}
      {load === "forbidden" && (
        <StateView
          state="forbidden"
          title={t("admin.logs.forbiddenTitle")}
          description={t("admin.logs.forbiddenBody")}
        />
      )}
      {load === "error" && (
        <StateView
          state="error"
          title={t("admin.logs.errorTitle")}
          description={t("admin.logs.errorBody")}
          actionLabel={t("admin.logs.retry")}
          onAction={() => setReload((value) => value + 1)}
        />
      )}
      {load === "ready" && (
        <Card className="space-y-3">
          {total === 0 ? (
            <p className="py-6 text-center text-body text-ink-3">{t("admin.logs.empty")}</p>
          ) : (
            <div className="overflow-x-auto">
              {tab === "logs" ? <LogsTable page={logs} /> : <AuditTable page={audit} />}
            </div>
          )}
          <div className="flex flex-wrap items-center justify-between gap-2 text-caption text-ink-3">
            <span>{t("admin.logs.count", { total })}</span>
            <div className="flex gap-2">
              <Button
                size="sm"
                variant="secondary"
                disabled={offset === 0}
                onClick={() => {
                  setLoad("loading");
                  setOffset(Math.max(0, offset - PAGE_SIZE));
                }}
              >
                {t("admin.logs.previous")}
              </Button>
              <Button
                size="sm"
                variant="secondary"
                disabled={offset + PAGE_SIZE >= total}
                onClick={() => {
                  setLoad("loading");
                  setOffset(offset + PAGE_SIZE);
                }}
              >
                {t("admin.logs.next")}
              </Button>
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}

function LogsTable({ page }: { page: LogPage | null }) {
  const { t } = useTranslation();
  if (page === null) {
    return null;
  }
  return (
    <table className="w-full min-w-[720px] border-collapse text-caption">
      <thead>
        <tr className="text-start text-ink-3">
          <th className="py-2 text-start">{t("admin.logs.time")}</th>
          <th className="py-2 text-start">{t("admin.logs.level")}</th>
          <th className="py-2 text-start">{t("admin.logs.event")}</th>
          <th className="py-2 text-start">{t("admin.logs.requestId")}</th>
          <th className="py-2 text-start">{t("admin.logs.data")}</th>
        </tr>
      </thead>
      <tbody>
        {page.items.map((item, index) => (
          <tr key={`${item.timestamp}-${index}`} className="border-t border-line align-top">
            <td className="py-2 text-ink-2" dir="ltr">
              {item.timestamp ?? "—"}
            </td>
            <td className="py-2">
              <Badge tone={levelTone(item.level)}>{item.level ?? "—"}</Badge>
            </td>
            <td className="py-2 font-semibold text-ink-1" dir="ltr">
              {item.event ?? "—"}
            </td>
            <td className="py-2 text-ink-3" dir="ltr">
              {item.request_id ?? "—"}
            </td>
            <td className="max-w-[280px] py-2 text-ink-2">
              <span className="line-clamp-2 break-all" dir="ltr">
                {JSON.stringify(item.data)}
              </span>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function AuditTable({ page }: { page: AuditPage | null }) {
  const { t } = useTranslation();
  if (page === null) {
    return null;
  }
  return (
    <table className="w-full min-w-[720px] border-collapse text-caption">
      <thead>
        <tr className="text-start text-ink-3">
          <th className="py-2 text-start">{t("admin.logs.time")}</th>
          <th className="py-2 text-start">{t("admin.logs.actor")}</th>
          <th className="py-2 text-start">{t("admin.logs.action")}</th>
          <th className="py-2 text-start">{t("admin.logs.target")}</th>
          <th className="py-2 text-start">{t("admin.logs.requestId")}</th>
          <th className="py-2 text-start">{t("admin.logs.diff")}</th>
        </tr>
      </thead>
      <tbody>
        {page.items.map((item) => (
          <tr key={item.id} className="border-t border-line align-top">
            <td className="py-2 text-ink-2" dir="ltr">
              {new Date(item.created_at).toLocaleString()}
            </td>
            <td className="py-2 text-ink-3" dir="ltr">
              {item.actor_id ?? "—"}
            </td>
            <td className="py-2 font-semibold text-ink-1" dir="ltr">
              {item.action}
            </td>
            <td className="py-2 text-ink-2" dir="ltr">
              {item.entity}
              {item.entity_id ? `:${item.entity_id}` : ""}
            </td>
            <td className="py-2 text-ink-3" dir="ltr">
              {item.request_id ?? "—"}
            </td>
            <td className="max-w-[280px] py-2 text-ink-2">
              <span className="line-clamp-2 break-all" dir="ltr">
                {JSON.stringify(item.diff)}
              </span>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function levelTone(level: string | null): "neutral" | "info" | "warning" | "negative" {
  if (level === "ERROR" || level === "CRITICAL") {
    return "negative";
  }
  if (level === "WARNING") {
    return "warning";
  }
  return level === "INFO" ? "info" : "neutral";
}
