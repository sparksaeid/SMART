/** Economic calendar with day timeline, filters and next high-impact countdown. */

import { CalendarClock, Globe2 } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import { StateView } from "../../design/StateView";
import { Badge } from "../../design/primitives/Badge";
import { Banner } from "../../design/primitives/Banner";
import { Card } from "../../design/primitives/Card";
import { Segmented } from "../../design/primitives/Segmented";
import { Switch } from "../../design/primitives/Switch";
import { formatDateTime } from "../../lib/format";
import type { Language } from "../strategies/types";
import { NewsFilterCard } from "./NewsFilterCard";
import type { Impact, NewsClient, NewsEvent, NewsHealth } from "./types";

interface NewsScreenProps {
  client: NewsClient;
  token: string;
  initialNow?: Date;
  showFilter?: boolean;
}

type Status = "loading" | "ready" | "error";

export function NewsScreen({ client, token, initialNow, showFilter = true }: NewsScreenProps) {
  const { t, i18n } = useTranslation();
  const language: Language = i18n.resolvedLanguage === "fa" ? "fa" : "en";
  const [status, setStatus] = useState<Status>("loading");
  const [events, setEvents] = useState<NewsEvent[]>([]);
  const [health, setHealth] = useState<NewsHealth | null>(null);
  const [impact, setImpact] = useState<Impact | "all">("all");
  const [currency, setCurrency] = useState("all");
  const [affectsOnly, setAffectsOnly] = useState(false);
  const [reload, setReload] = useState(0);
  const [now, setNow] = useState(() => initialNow ?? new Date());

  useEffect(() => {
    if (initialNow) {
      return;
    }
    const timer = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(timer);
  }, [initialNow]);

  useEffect(() => {
    let active = true;
    const from = new Date(now.getTime() - 24 * 3600 * 1000).toISOString();
    const to = new Date(now.getTime() + 7 * 24 * 3600 * 1000).toISOString();
    Promise.all([
      client.list(token, {
        from,
        to,
        currency: currency === "all" ? undefined : currency,
        impact: impact === "all" ? undefined : impact,
        affectsOnly,
      }),
      client.health(token),
    ])
      .then(([list, state]) => {
        if (active) {
          setEvents(list.items);
          setHealth(state);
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
    // `now` is intentionally sampled on mount/filter changes; the countdown ticks separately.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [client, token, impact, currency, affectsOnly, reload]);

  const currencies = useMemo(
    () => [...new Set(events.map((event) => event.currency))].sort(),
    [events],
  );
  const nextHigh = useMemo(
    () => events.find((event) => event.impact === "high" && new Date(event.time_utc) > now),
    [events, now],
  );
  const groups = useMemo(() => groupByDay(events), [events]);

  if (status === "loading") {
    return <StateView state="loading" title={t("news.loading")} />;
  }
  if (status === "error") {
    return (
      <StateView
        state="error"
        title={t("news.errorTitle")}
        description={t("news.errorBody")}
        actionLabel={t("news.retry")}
        onAction={() => {
          setStatus("loading");
          setReload((value) => value + 1);
        }}
      />
    );
  }

  return (
    <div className="space-y-4">
      <header className="space-y-1">
        <h1 className="text-title text-ink-1">{t("news.title")}</h1>
        <p className="text-body text-ink-2">{t("news.subtitle")}</p>
      </header>

      {showFilter && <NewsFilterCard token={token} />}

      {health && health.status !== "healthy" && (
        <Banner
          tone={health.status === "degraded" ? "negative" : "warning"}
          title={t(`news.health.${health.status}`)}
        >
          {t("news.health.body", { count: health.event_count })}
        </Banner>
      )}

      <Card className="space-y-3">
        <Segmented
          label={t("news.impactFilter")}
          value={impact}
          onChange={(value) => setImpact(value as Impact | "all")}
          options={(["all", "high", "medium", "low"] as const).map((value) => ({
            value,
            label: t(`news.impacts.${value}`),
          }))}
        />
        <div className="flex flex-wrap gap-2" role="group" aria-label={t("news.currencyFilter")}>
          {["all", ...currencies].map((value) => (
            <button
              key={value}
              type="button"
              aria-pressed={currency === value}
              onClick={() => setCurrency(value)}
              className={`min-h-9 cursor-pointer rounded-full px-3 text-caption font-semibold transition-colors ${
                currency === value
                  ? "bg-accent-strong text-white"
                  : "bg-surface-2 text-ink-2 hover:bg-surface-3"
              }`}
            >
              {value === "all" ? t("news.all") : value}
            </button>
          ))}
        </div>
        <Switch
          checked={affectsOnly}
          onChange={setAffectsOnly}
          label={t("news.affectsOnly")}
          description={t("news.affectsHint")}
        />
      </Card>

      <Card className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <CalendarClock size={18} className="text-accent" aria-hidden />
          <div>
            <p className="text-caption text-ink-3">{t("news.nextHigh")}</p>
            <p className="text-body font-semibold text-ink-1">
              {nextHigh ? nextHigh.title : t("news.noHigh")}
            </p>
          </div>
        </div>
        <p className="text-headline font-semibold text-ink-1" dir="ltr">
          {nextHigh ? countdown(nextHigh.time_utc, now) : "—"}
        </p>
      </Card>

      {events.length === 0 ? (
        <StateView state="empty" title={t("news.empty")} description={t("news.emptyBody")} />
      ) : (
        <div className="space-y-4">
          {groups.map(([day, items]) => (
            <section key={day} className="space-y-2">
              <h2 className="flex items-center gap-2 text-caption font-semibold text-ink-3">
                <Globe2 size={14} aria-hidden />
                {formatDateTime(new Date(`${day}T00:00:00Z`), language)}
              </h2>
              <Card padded={false} className="px-4">
                {items.map((event) => (
                  <EventRow key={event.id} event={event} language={language} now={now} />
                ))}
              </Card>
            </section>
          ))}
        </div>
      )}
    </div>
  );
}

function EventRow({ event, language, now }: { event: NewsEvent; language: Language; now: Date }) {
  const { t } = useTranslation();
  const tone =
    event.impact === "high" ? "negative" : event.impact === "medium" ? "warning" : "neutral";
  const past = new Date(event.time_utc) < now;
  return (
    <div className="flex items-start gap-3 border-b border-line py-3 last:border-b-0">
      <div className="w-12 shrink-0 text-caption text-ink-3" dir="ltr">
        {new Intl.DateTimeFormat(language === "fa" ? "fa-IR" : "en-GB", {
          hour: "2-digit",
          minute: "2-digit",
          timeZone: "UTC",
        }).format(new Date(event.time_utc))}
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge tone="info">{event.currency}</Badge>
          <Badge tone={tone}>{t(`news.impacts.${event.impact}`)}</Badge>
          {event.affects && <Badge tone="accent">{t("news.affects")}</Badge>}
          {event.actual && <Badge tone={past ? "positive" : "neutral"}>{event.actual}</Badge>}
        </div>
        <p className="mt-1 text-body font-medium text-ink-1">{event.title}</p>
        {(event.forecast || event.previous) && (
          <p className="mt-0.5 text-caption text-ink-3" dir="ltr">
            {event.forecast ? `${t("news.forecast")} ${event.forecast}` : ""}
            {event.forecast && event.previous ? " · " : ""}
            {event.previous ? `${t("news.previous")} ${event.previous}` : ""}
          </p>
        )}
      </div>
    </div>
  );
}

function groupByDay(events: NewsEvent[]): [string, NewsEvent[]][] {
  const groups = new Map<string, NewsEvent[]>();
  for (const event of events) {
    const day = event.time_utc.slice(0, 10);
    groups.set(day, [...(groups.get(day) ?? []), event]);
  }
  return [...groups.entries()].sort(([a], [b]) => a.localeCompare(b));
}

function countdown(target: string, now: Date): string {
  const seconds = Math.max(0, Math.floor((new Date(target).getTime() - now.getTime()) / 1000));
  const days = Math.floor(seconds / 86400);
  const hours = Math.floor((seconds % 86400) / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const rest = seconds % 60;
  const clock = `${String(hours).padStart(2, "0")}:${String(minutes).padStart(2, "0")}:${String(rest).padStart(2, "0")}`;
  return days > 0 ? `${days}d ${clock}` : clock;
}
