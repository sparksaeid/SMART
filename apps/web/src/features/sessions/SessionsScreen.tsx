/** Session presets, timeline and per-weekday editor. */

import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { Card } from "../../design/primitives/Card";
import { Segmented } from "../../design/primitives/Segmented";
import { Select } from "../../design/primitives/Select";
import { SessionWindowEditor } from "./SessionWindowEditor";
import { SessionsTimeline } from "./SessionsTimeline";
import { preset, type SessionConfig } from "./types";

const PRESET_KEYS = ["tokyo", "london", "new_york", "overlap", "24x5"] as const;
const TIMEZONES = ["UTC", "Asia/Tokyo", "Europe/London", "America/New_York"];

export function SessionsScreen() {
  const { t } = useTranslation();
  const [presetKey, setPresetKey] = useState<(typeof PRESET_KEYS)[number]>("london");
  const [config, setConfig] = useState<SessionConfig>(() => preset("london"));
  const [now, setNow] = useState(() => new Date());

  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 60_000);
    return () => window.clearInterval(timer);
  }, []);

  const choose = (key: string) => {
    const selected = key as (typeof PRESET_KEYS)[number];
    setPresetKey(selected);
    setConfig(preset(selected));
  };

  return (
    <div className="space-y-4">
      <header className="space-y-1">
        <h1 className="text-title text-ink-1">{t("sessions.title")}</h1>
        <p className="text-body text-ink-2">{t("sessions.subtitle")}</p>
      </header>

      <Card className="space-y-3">
        <Segmented
          label={t("sessions.preset")}
          value={presetKey}
          onChange={choose}
          options={PRESET_KEYS.map((key) => ({
            value: key,
            label: t(`sessions.presets.${key}`),
          }))}
        />
        <Select
          label={t("sessions.timezone")}
          value={config.timezone}
          onChange={(value) => setConfig({ ...config, timezone: value })}
          options={TIMEZONES.map((zone) => ({ value: zone, label: zone }))}
        />
      </Card>

      <SessionsTimeline config={config} now={now} />
      <SessionWindowEditor config={config} onChange={setConfig} />
    </div>
  );
}
