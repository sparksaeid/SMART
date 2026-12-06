/** Published strategy catalog. */

import { ChevronRight, Layers } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useLocation } from "react-router-dom";

import { StateView } from "../../design/StateView";
import { Badge } from "../../design/primitives/Badge";
import { Banner } from "../../design/primitives/Banner";
import { Card } from "../../design/primitives/Card";
import type { CatalogItem, StrategyClient } from "./types";

interface CatalogProps {
  client: StrategyClient;
  token: string;
}

type Status = "loading" | "ready" | "error";

export function Catalog({ client, token }: CatalogProps) {
  const { t, i18n } = useTranslation();
  const location = useLocation();
  const [status, setStatus] = useState<Status>("loading");
  const [items, setItems] = useState<CatalogItem[]>([]);
  const [reload, setReload] = useState(0);
  const created = Boolean((location.state as { created?: boolean } | null)?.created);

  useEffect(() => {
    let active = true;
    client
      .list(token)
      .then((response) => {
        if (active) {
          setItems(response.items);
          setStatus("ready");
        }
      })
      .catch(() => {
        if (active) {
          setStatus("error");
        }
      });
    return () => {
      active = false;
    };
  }, [client, reload, token]);

  const retry = () => {
    setStatus("loading");
    setReload((current) => current + 1);
  };

  if (status === "loading") {
    return <StateView state="loading" title={t("strategies.loading")} />;
  }
  if (status === "error") {
    return (
      <StateView
        state="error"
        title={t("strategies.error")}
        description={t("strategies.errorBody")}
        actionLabel={t("strategies.retry")}
        onAction={retry}
      />
    );
  }
  if (items.length === 0) {
    return (
      <StateView
        state="empty"
        title={t("strategies.empty")}
        description={t("strategies.emptyBody")}
      />
    );
  }

  return (
    <div className="space-y-4">
      {created && (
        <Banner tone="info" title={t("strategies.created")}>
          {t("strategies.createdBody")}
        </Banner>
      )}
      <header className="space-y-1">
        <h1 className="text-title text-ink-1">{t("strategies.title")}</h1>
        <p className="text-body text-ink-2">{t("strategies.subtitle")}</p>
      </header>
      <div className="space-y-3">
        {items.map((item) => (
          <Link
            key={item.key}
            to={`/strategies/${item.key}`}
            className="block rounded-card focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
          >
            <Card className="cursor-pointer transition-colors duration-200 hover:bg-surface-2">
              <div className="flex items-start justify-between gap-3">
                <div className="flex min-w-0 items-center gap-3">
                  <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-accent-soft text-accent">
                    <Layers size={18} aria-hidden />
                  </span>
                  <div className="min-w-0">
                    <h2 className="text-headline text-ink-1">{item.name}</h2>
                    <p className="mt-0.5 line-clamp-2 text-caption text-ink-2">
                      {item.description}
                    </p>
                  </div>
                </div>
                <ChevronRight
                  className="mt-1 h-4 w-4 shrink-0 text-ink-3 rtl:-scale-x-100"
                  aria-hidden
                />
              </div>
              <div className="mt-3 flex flex-wrap items-center gap-2 text-caption text-ink-3">
                <Badge tone="accent">v{item.version}</Badge>
                <span>{t("strategies.minEngine", { version: item.min_engine_version })}</span>
                <span aria-hidden>·</span>
                <span>{formatDate(item.published_at, i18n.language)}</span>
              </div>
            </Card>
          </Link>
        ))}
      </div>
    </div>
  );
}

function formatDate(value: string, language: string): string {
  return new Intl.DateTimeFormat(language === "fa" ? "fa-IR" : "en-GB", {
    dateStyle: "medium",
  }).format(new Date(value));
}
