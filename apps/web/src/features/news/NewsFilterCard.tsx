/** Per-instance news gate settings. */

import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "../../design/primitives/Button";
import { Card } from "../../design/primitives/Card";
import { NumberStepper } from "../../design/primitives/NumberStepper";
import { Switch } from "../../design/primitives/Switch";
import { InstancePicker } from "../instances/InstancePicker";
import { instanceConfigClient, type InstanceSummary } from "../instances/config";

interface NewsSettings {
  enabled: boolean;
  impacts: string[];
  minutes_before: number;
  minutes_after: number;
  protect_open_positions: boolean;
}

const DEFAULT: NewsSettings = {
  enabled: true,
  impacts: ["high"],
  minutes_before: 30,
  minutes_after: 30,
  protect_open_positions: false,
};

export function NewsFilterCard({ token }: { token: string }) {
  const { t } = useTranslation();
  const [instances, setInstances] = useState<InstanceSummary[]>([]);
  const [instanceId, setInstanceId] = useState("");
  const [settings, setSettings] = useState<NewsSettings>(DEFAULT);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState(false);

  useEffect(() => {
    instanceConfigClient
      .list(token)
      .then((result) => {
        setInstances(result.items);
        setInstanceId((current) => current || result.items[0]?.id || "");
      })
      .catch(() => setError(true));
  }, [token]);

  useEffect(() => {
    if (!instanceId) {
      return;
    }
    instanceConfigClient
      .get(token, instanceId)
      .then((result) => {
        setSettings({ ...DEFAULT, ...(result.news_config as unknown as NewsSettings) });
        setSaved(false);
        setError(false);
      })
      .catch(() => setError(true));
  }, [instanceId, token]);

  const save = async () => {
    if (!instanceId) {
      return;
    }
    try {
      await instanceConfigClient.save(token, instanceId, {
        news_config: settings as unknown as Record<string, unknown>,
      });
      setSaved(true);
      setError(false);
    } catch {
      setError(true);
    }
  };

  const highOnly = !settings.impacts.includes("medium") && !settings.impacts.includes("low");

  return (
    <Card className="space-y-3">
      <div>
        <h2 className="text-headline text-ink-1">{t("instanceConfig.newsTitle")}</h2>
        <p className="mt-1 text-caption text-ink-3">{t("instanceConfig.newsBody")}</p>
      </div>
      {instances.length > 0 ? (
        <InstancePicker instances={instances} value={instanceId} onChange={setInstanceId} />
      ) : (
        <p className="text-body text-ink-2">{t("instanceConfig.empty")}</p>
      )}
      <Switch
        checked={settings.enabled}
        onChange={(enabled) => {
          setSettings({ ...settings, enabled });
          setSaved(false);
        }}
        label={t("instanceConfig.newsEnabled")}
      />
      <Switch
        checked={highOnly}
        onChange={(value) => {
          setSettings({ ...settings, impacts: value ? ["high"] : ["high", "medium", "low"] });
          setSaved(false);
        }}
        label={t("instanceConfig.newsHighOnly")}
      />
      <Switch
        checked={settings.protect_open_positions}
        onChange={(protect_open_positions) => {
          setSettings({ ...settings, protect_open_positions });
          setSaved(false);
        }}
        label={t("instanceConfig.newsProtect")}
      />
      <NumberStepper
        label={t("instanceConfig.newsBefore")}
        value={settings.minutes_before}
        min={0}
        max={240}
        step={5}
        unit={t("instanceConfig.minutes")}
        onChange={(minutes_before) => {
          setSettings({ ...settings, minutes_before });
          setSaved(false);
        }}
      />
      <NumberStepper
        label={t("instanceConfig.newsAfter")}
        value={settings.minutes_after}
        min={0}
        max={240}
        step={5}
        unit={t("instanceConfig.minutes")}
        onChange={(minutes_after) => {
          setSettings({ ...settings, minutes_after });
          setSaved(false);
        }}
      />
      {error && <p className="text-caption text-negative">{t("instanceConfig.loadError")}</p>}
      <Button fullWidth disabled={!instanceId} onClick={() => void save()}>
        {saved ? t("instanceConfig.saved") : t("instanceConfig.save")}
      </Button>
    </Card>
  );
}
