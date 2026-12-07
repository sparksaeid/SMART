/** 24-hour weekday timeline with overlaps, active windows and current marker. */

import { useTranslation } from "react-i18next";

import { Badge } from "../../design/primitives/Badge";
import { Card } from "../../design/primitives/Card";
import { DAY_KEYS, splitWindow, type SessionConfig } from "./types";

interface SessionsTimelineProps {
  config: SessionConfig;
  now: Date;
}

interface DaySegment {
  day: number;
  start: number;
  end: number;
  close: boolean;
}

function segments(config: SessionConfig): DaySegment[] {
  const result: DaySegment[] = [];
  for (const [rawDay, windows] of Object.entries(config.windows)) {
    const day = Number(rawDay);
    for (const window of windows) {
      for (const piece of splitWindow(window)) {
        const target = piece.start === 0 && window.start !== "00:00" ? (day + 1) % 7 : day;
        result.push({ day: target, ...piece, close: window.close_positions });
      }
    }
  }
  return result;
}

function localParts(now: Date, timezone: string): { day: number; minutes: number } {
  const formatter = new Intl.DateTimeFormat("en-US", {
    timeZone: timezone,
    weekday: "short",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  });
  const parts = Object.fromEntries(
    formatter.formatToParts(now).map((part) => [part.type, part.value]),
  );
  const weekdays: Record<string, number> = {
    Mon: 0,
    Tue: 1,
    Wed: 2,
    Thu: 3,
    Fri: 4,
    Sat: 5,
    Sun: 6,
  };
  const day = weekdays[parts.weekday ?? "Mon"] ?? 0;
  const minutes = Number(parts.hour ?? 0) * 60 + Number(parts.minute ?? 0);
  return { day, minutes };
}

export function SessionsTimeline({ config, now }: SessionsTimelineProps) {
  const { t } = useTranslation();
  const segmentsForWeek = segments(config);
  const { day: today, minutes: current } = localParts(now, config.timezone);
  const counts = Array.from({ length: 7 }, () => Array<number>(24).fill(0));
  for (const segment of segmentsForWeek) {
    const first = Math.floor(segment.start / 60);
    const last = Math.ceil(segment.end / 60);
    for (let hour = first; hour < last; hour += 1) {
      counts[segment.day][hour] += 1;
    }
  }
  const active = segmentsForWeek.filter(
    (segment) => segment.day === today && segment.start <= current && current < segment.end,
  );
  const activeCount = active.length;
  const overlap = activeCount > 1;
  const marker = (current / 1440) * 100;

  return (
    <Card className="space-y-3">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h2 className="text-headline text-ink-1">{t("sessions.timeline")}</h2>
          <p className="mt-0.5 text-caption text-ink-3">
            {t("sessions.timezoneValue", { value: config.timezone })}
          </p>
        </div>
        <Badge tone={activeCount === 0 ? "neutral" : overlap ? "info" : "positive"} dot>
          {activeCount === 0
            ? t("sessions.closedNow")
            : overlap
              ? t("sessions.overlapNow")
              : t("sessions.openNow")}
        </Badge>
      </div>

      <div className="flex items-center justify-between text-caption text-ink-3" aria-hidden>
        <span>00</span>
        <span>06</span>
        <span>12</span>
        <span>18</span>
        <span>24</span>
      </div>

      <div className="space-y-1" dir="ltr">
        {DAY_KEYS.map((key, day) => (
          <div key={key} className="flex items-center gap-2">
            <span className="w-8 shrink-0 text-caption text-ink-3">
              {t(`sessions.days.${key}`)}
            </span>
            <div
              className="relative grid h-5 flex-1 grid-cols-[repeat(24,minmax(0,1fr))] gap-px overflow-hidden rounded-sm bg-surface-3"
              role="img"
              aria-label={t("sessions.dayRow", { day: t(`sessions.days.${key}`) })}
            >
              {counts[day].map((count, hour) => (
                <span
                  key={hour}
                  className={count > 1 ? "bg-info" : count === 1 ? "bg-accent" : "bg-surface-3"}
                  aria-hidden
                />
              ))}
              {day === today && (
                <span
                  className="absolute top-0 h-full w-0.5 bg-warning"
                  style={{ insetInlineStart: `${marker}%` }}
                  aria-hidden
                />
              )}
            </div>
          </div>
        ))}
      </div>

      <div className="flex flex-wrap items-center gap-3 text-caption text-ink-3">
        <Legend className="bg-accent" label={t("sessions.legendOpen")} />
        <Legend className="bg-info" label={t("sessions.legendOverlap")} />
        <Legend className="bg-warning" label={t("sessions.legendNow")} />
      </div>

      <div className="rounded-card bg-surface-2 p-3">
        {active.length === 0 ? (
          <p className="text-body text-ink-2">{t("sessions.noActive")}</p>
        ) : (
          <ul className="space-y-1">
            {active.map((segment, index) => (
              <li key={index} className="flex items-center justify-between gap-2 text-caption">
                <span className="text-ink-1" dir="ltr">
                  {formatMinutes(segment.start)} – {formatMinutes(segment.end)}
                </span>
                <Badge tone={segment.close ? "warning" : "positive"}>
                  {segment.close ? t("sessions.closeAtEnd") : t("sessions.blockOnly")}
                </Badge>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Card>
  );
}

function Legend({ className, label }: { className: string; label: string }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span className={`h-2 w-3 rounded-sm ${className}`} aria-hidden />
      {label}
    </span>
  );
}

function formatMinutes(value: number): string {
  const hour = Math.floor(value / 60) % 24;
  const minute = value % 60;
  return `${String(hour).padStart(2, "0")}:${String(minute).padStart(2, "0")}`;
}
