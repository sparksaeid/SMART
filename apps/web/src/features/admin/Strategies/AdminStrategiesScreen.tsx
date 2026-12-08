/** Desktop-friendly admin strategy catalog and version actions. */

import { ArrowLeft, Database, History, ShieldAlert, Upload } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { StateView } from "../../../design/StateView";
import { Badge } from "../../../design/primitives/Badge";
import { Banner } from "../../../design/primitives/Banner";
import { Button } from "../../../design/primitives/Button";
import { Card } from "../../../design/primitives/Card";
import { ApiError } from "../../../lib/api";
import { formatDateTime } from "../../../lib/format";
import type { Language } from "../../strategies/types";
import { StrategyActionDialog } from "./StrategyActionDialog";
import type {
  AdminStrategiesClient,
  AdminStrategy,
  AdminStrategyVersion,
  StrategyAction,
} from "./types";

interface AdminStrategiesScreenProps {
  client: AdminStrategiesClient;
  token: string;
}

type LoadState = "loading" | "ready" | "error" | "forbidden";

export function AdminStrategiesScreen({ client, token }: AdminStrategiesScreenProps) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const language: Language = i18n.resolvedLanguage === "fa" ? "fa" : "en";
  const [load, setLoad] = useState<LoadState>("loading");
  const [items, setItems] = useState<AdminStrategy[]>([]);
  const [reload, setReload] = useState(0);
  const [action, setAction] = useState<StrategyAction | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let active = true;
    client
      .list(token)
      .then((response) => {
        if (active) {
          setItems(response.items);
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

  const submit = useCallback(
    async (payload?: Record<string, string>) => {
      if (action === null) {
        return;
      }
      setBusy(true);
      setFailed(false);
      try {
        const version = action.version.version;
        if (action.kind === "publish") {
          await client.publish(token, action.version.id);
          setNotice(t("admin.strategies.notices.published", { version }));
        } else if (action.kind === "deprecate") {
          await client.deprecate(token, action.version.id, {
            message_en: payload?.message_en ?? "",
            message_fa: payload?.message_fa ?? "",
          });
          setNotice(t("admin.strategies.notices.deprecated", { version }));
        } else if (action.kind === "changelog") {
          await client.updateChangelog(token, action.version.id, {
            changelog_en: payload?.changelog_en ?? "",
            changelog_fa: payload?.changelog_fa ?? "",
          });
          setNotice(t("admin.strategies.notices.changelogSaved", { version }));
        } else {
          const stopped = await client.forceStop(token, action.version.id);
          setNotice(
            t("admin.strategies.notices.stopped", {
              version,
              count: stopped.stopped,
            }),
          );
        }
        setAction(null);
        setReload((value) => value + 1);
      } catch {
        setFailed(true);
      } finally {
        setBusy(false);
      }
    },
    [action, client, t, token],
  );

  if (load === "loading") {
    return <StateView state="loading" title={t("admin.strategies.loading")} />;
  }
  if (load === "forbidden") {
    return (
      <StateView
        state="forbidden"
        title={t("admin.strategies.forbiddenTitle")}
        description={t("admin.strategies.forbiddenBody")}
      />
    );
  }
  if (load === "error") {
    return (
      <StateView
        state="error"
        title={t("admin.strategies.errorTitle")}
        description={t("admin.strategies.errorBody")}
        actionLabel={t("admin.strategies.retry")}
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
        {t("admin.strategies.back")}
      </Button>

      <header className="space-y-1">
        <div className="flex items-center gap-2">
          <span className="flex h-9 w-9 items-center justify-center rounded-full bg-accent-soft text-accent">
            <Database size={18} aria-hidden />
          </span>
          <h1 className="text-title text-ink-1">{t("admin.strategies.title")}</h1>
        </div>
        <p className="text-body text-ink-2">{t("admin.strategies.subtitle")}</p>
      </header>

      {notice && (
        <Banner tone="info" title={t("admin.strategies.notices.title")}>
          {notice}
        </Banner>
      )}
      {failed && (
        <Banner tone="negative" title={t("admin.strategies.actionError")}>
          {t("admin.strategies.errorBody")}
        </Banner>
      )}

      {items.length === 0 ? (
        <Card>
          <StateView
            state="empty"
            title={t("admin.strategies.emptyTitle")}
            description={t("admin.strategies.emptyBody")}
          />
        </Card>
      ) : (
        items.map((strategy) => (
          <Card key={strategy.id} className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-headline text-ink-1" dir="ltr">
                  {strategy.key}
                </h2>
                <p className="text-caption text-ink-3">{strategy.name}</p>
              </div>
              <Badge tone={strategy.status === "active" ? "positive" : "neutral"}>
                {t(`admin.strategies.status.${strategy.status}`)}
              </Badge>
            </div>

            <div className="divide-y divide-line">
              {strategy.versions.map((version) => (
                <VersionRow
                  key={version.id}
                  version={version}
                  language={language}
                  onAction={(kind) => {
                    setFailed(false);
                    setAction({ kind, version });
                  }}
                />
              ))}
            </div>
          </Card>
        ))
      )}

      {action && (
        <StrategyActionDialog
          action={action}
          busy={busy}
          onCancel={() => setAction(null)}
          onSubmit={(payload) => void submit(payload)}
        />
      )}
    </div>
  );
}

function VersionRow({
  version,
  language,
  onAction,
}: {
  version: AdminStrategyVersion;
  language: Language;
  onAction: (kind: StrategyAction["kind"]) => void;
}) {
  const { t } = useTranslation();
  const changelog = language === "fa" ? version.changelog_fa : version.changelog_en;
  return (
    <div className="space-y-2 py-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-body font-semibold text-ink-1" dir="ltr">
          v{version.version}
        </span>
        <Badge tone={version.status === "published" ? "positive" : "neutral"}>
          {t(`admin.strategies.status.${version.status}`)}
        </Badge>
        <Badge tone="info">{t("admin.strategies.adoption", { count: version.adoption })}</Badge>
        {version.deprecated_at && <Badge tone="warning">{t("admin.strategies.deprecated")}</Badge>}
        {version.force_stopped_at && (
          <Badge tone="negative">{t("admin.strategies.forceStopped")}</Badge>
        )}
        {version.published_at && (
          <span className="text-caption text-ink-3">
            {formatDateTime(new Date(version.published_at), language)}
          </span>
        )}
      </div>
      <p className="whitespace-pre-line text-caption text-ink-2">{changelog}</p>
      <div className="flex flex-wrap gap-2">
        {version.status === "draft" ? (
          <>
            <Button
              size="sm"
              leadingIcon={<Upload size={16} aria-hidden />}
              onClick={() => onAction("publish")}
            >
              {t("admin.strategies.actions.publish")}
            </Button>
            <Button
              size="sm"
              variant="secondary"
              leadingIcon={<History size={16} aria-hidden />}
              onClick={() => onAction("changelog")}
            >
              {t("admin.strategies.actions.changelog")}
            </Button>
          </>
        ) : (
          <>
            <Button
              size="sm"
              variant="secondary"
              leadingIcon={<ShieldAlert size={16} aria-hidden />}
              onClick={() => onAction("deprecate")}
            >
              {t("admin.strategies.actions.deprecate")}
            </Button>
            <Button
              size="sm"
              variant="danger"
              leadingIcon={<ShieldAlert size={16} aria-hidden />}
              onClick={() => onAction("forceStop")}
            >
              {t("admin.strategies.actions.forceStop")}
            </Button>
          </>
        )}
      </div>
    </div>
  );
}
