/** Admin dashboard: platform metrics and component health. */

import { Activity, FlaskConical, Layers, PlayCircle, Server, Users } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { StateView } from "../../../design/StateView";
import { Badge } from "../../../design/primitives/Badge";
import { Card } from "../../../design/primitives/Card";
import { ApiError } from "../../../lib/api";
import type { DashboardClient, DashboardComponent, DashboardHealth } from "./types";

interface DashboardScreenProps {
  client: DashboardClient;
  token: string;
}

export function DashboardScreen({ client, token }: DashboardScreenProps) {
  const { t } = useTranslation();
  const [load, setLoad] = useState<"loading" | "ready" | "error" | "forbidden">("loading");
  const [health, setHealth] = useState<DashboardHealth | null>(null);
  const [reload, setReload] = useState(0);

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

  if (load === "loading") {
    return <StateView state="loading" title={t("admin.dashboard.loading")} />;
  }
  if (load === "forbidden") {
    return (
      <StateView
        state="forbidden"
        title={t("admin.dashboard.forbiddenTitle")}
        description={t("admin.dashboard.forbiddenBody")}
      />
    );
  }
  if (load === "error" || health === null) {
    return (
      <StateView
        state="error"
        title={t("admin.dashboard.errorTitle")}
        description={t("admin.dashboard.errorBody")}
        actionLabel={t("admin.dashboard.retry")}
        onAction={() => {
          setLoad("loading");
          setReload((value) => value + 1);
        }}
      />
    );
  }

  const metrics = health.metrics;
  const cards = [
    { key: "activeUsers", value: metrics.active_users, Icon: Users },
    { key: "activeInstances", value: metrics.active_instances, Icon: Layers },
    { key: "paperRunning", value: metrics.paper_running, Icon: PlayCircle },
    { key: "runningBacktests", value: metrics.running_backtests, Icon: FlaskConical },
    {
      key: "queueDepth",
      value: metrics.queue_depth ?? "—",
      Icon: Server,
    },
    {
      key: "failureRate",
      value:
        metrics.backtest_failure_rate === null
          ? "—"
          : `${(metrics.backtest_failure_rate * 100).toFixed(1)}%`,
      Icon: Activity,
    },
  ];

  return (
    <div className="space-y-4">
      <header className="space-y-1">
        <h1 className="text-title text-ink-1">{t("admin.dashboard.title")}</h1>
        <p className="text-body text-ink-2">{t("admin.dashboard.subtitle")}</p>
        <p className="text-caption text-ink-3">
          {t("admin.dashboard.asOf", {
            at: new Date(health.generated_at).toLocaleString(),
          })}
        </p>
      </header>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {cards.map(({ key, value, Icon }) => (
          <Card key={key} className="flex items-center gap-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-full bg-surface-2 text-accent">
              <Icon size={18} aria-hidden />
            </span>
            <div>
              <p className="text-caption text-ink-3">{t(`admin.dashboard.metrics.${key}`)}</p>
              <p className="text-title tabular-nums text-ink-1">{value}</p>
            </div>
          </Card>
        ))}
      </div>

      <Card className="space-y-3">
        <h2 className="text-headline text-ink-1">{t("admin.dashboard.components")}</h2>
        <div className="space-y-2">
          {health.components.map((component) => (
            <ComponentRow key={component.name} component={component} />
          ))}
        </div>
      </Card>
    </div>
  );
}

function ComponentRow({ component }: { component: DashboardComponent }) {
  const { t } = useTranslation();
  const tone =
    component.status === "ok"
      ? "positive"
      : component.status === "degraded"
        ? "warning"
        : component.status === "down"
          ? "negative"
          : "neutral";
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 rounded-card bg-surface-2 px-3 py-2">
      <div>
        <p className="text-body font-medium text-ink-1">
          {t(`admin.dashboard.componentNames.${component.name}`, component.name)}
        </p>
        <p className="text-caption text-ink-3">{component.detail ?? "—"}</p>
      </div>
      <Badge tone={tone}>{t(`admin.dashboard.status.${component.status}`)}</Badge>
    </div>
  );
}
