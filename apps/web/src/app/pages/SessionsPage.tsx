/** Session presets and per-weekday windows bound to one instance. */

import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "../../design/primitives/Button";
import { Card } from "../../design/primitives/Card";
import { Segmented } from "../../design/primitives/Segmented";
import { Select } from "../../design/primitives/Select";
import { useAuth } from "../../features/auth/AuthContext";
import { InstancePicker } from "../../features/instances/InstancePicker";
import { instanceConfigClient, type InstanceSummary } from "../../features/instances/config";
import { SessionWindowEditor } from "../../features/sessions/SessionWindowEditor";
import { SessionsTimeline } from "../../features/sessions/SessionsTimeline";
import { preset, type SessionConfig } from "../../features/sessions/types";

const PRESET_KEYS = ["tokyo", "london", "new_york", "overlap", "24x5"] as const;
const TIMEZONES = ["UTC", "Asia/Tokyo", "Europe/London", "America/New_York"];

export function SessionsPage() {
  const { t } = useTranslation();
  const { token } = useAuth();
  const [instances, setInstances] = useState<InstanceSummary[]>([]);
  const [instanceId, setInstanceId] = useState("");
  const [presetKey, setPresetKey] = useState<(typeof PRESET_KEYS)[number]>("london");
  const [config, setConfig] = useState<SessionConfig>(() => preset("london"));
  const [now, setNow] = useState(() => new Date());
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState(false);

  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 60_000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (!token) {
      return;
    }
    instanceConfigClient
      .list(token)
      .then((result) => {
        setInstances(result.items);
        setInstanceId((current) => current || result.items[0]?.id || "");
      })
      .catch(() => setError(true));
  }, [token]);

  useEffect(() => {
    if (!token || !instanceId) {
      return;
    }
    instanceConfigClient
      .get(token, instanceId)
      .then((result) => {
        setConfig(result.session_config as unknown as SessionConfig);
        setSaved(false);
        setError(false);
      })
      .catch(() => setError(true));
  }, [instanceId, token]);

  const choose = (key: string) => {
    const selected = key as (typeof PRESET_KEYS)[number];
    setPresetKey(selected);
    setConfig(preset(selected));
    setSaved(false);
  };

  const save = async () => {
    if (!token || !instanceId) {
      return;
    }
    try {
      await instanceConfigClient.save(token, instanceId, {
        session_config: config as unknown as Record<string, unknown>,
      });
      setSaved(true);
      setError(false);
    } catch {
      setError(true);
    }
  };

  return (
    <div className="space-y-4">
      <header className="space-y-1">
        <h1 className="text-title text-ink-1">{t("sessions.title")}</h1>
        <p className="text-body text-ink-2">{t("sessions.subtitle")}</p>
      </header>

      {instances.length > 0 ? (
        <InstancePicker instances={instances} value={instanceId} onChange={setInstanceId} />
      ) : (
        <p className="text-body text-ink-2">{t("instanceConfig.empty")}</p>
      )}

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
          onChange={(value) => {
            setConfig({ ...config, timezone: value });
            setSaved(false);
          }}
          options={TIMEZONES.map((zone) => ({ value: zone, label: zone }))}
        />
      </Card>

      <SessionsTimeline config={config} now={now} />
      <SessionWindowEditor
        config={config}
        onChange={(next) => {
          setConfig(next);
          setSaved(false);
        }}
      />
      {error && <p className="text-caption text-negative">{t("instanceConfig.loadError")}</p>}
      <Button fullWidth disabled={!instanceId} onClick={() => void save()}>
        {saved ? t("instanceConfig.saved") : t("instanceConfig.save")}
      </Button>
    </div>
  );
}
