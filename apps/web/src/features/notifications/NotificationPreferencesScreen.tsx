/** Per-type notification switches and quiet hours. */

import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { StateView } from "../../design/StateView";
import { Banner } from "../../design/primitives/Banner";
import { Card } from "../../design/primitives/Card";
import { Select } from "../../design/primitives/Select";
import { Switch } from "../../design/primitives/Switch";
import { formatTimeOfDay } from "../../lib/format";
import type { Language } from "../../lib/i18n";
import { CRITICAL_TYPES, TYPE_GROUPS } from "./catalog";
import type {
  NotificationClient,
  NotificationPreferences,
  NotificationPreferencesUpdate,
} from "./types";

export interface NotificationPreferencesScreenProps {
  client: NotificationClient;
  token: string;
}

type Status = "loading" | "ready" | "error";

const TIME_VALUES = Array.from({ length: 48 }, (_, index) => {
  const minutes = index * 30;
  const hours = String(Math.floor(minutes / 60)).padStart(2, "0");
  const remainder = String(minutes % 60).padStart(2, "0");
  return `${hours}:${remainder}`;
});

export function NotificationPreferencesScreen({
  client,
  token,
}: NotificationPreferencesScreenProps) {
  const { t, i18n } = useTranslation();
  const language: Language = i18n.resolvedLanguage === "fa" ? "fa" : "en";
  const [status, setStatus] = useState<Status>("loading");
  const [preferences, setPreferences] = useState<NotificationPreferences | null>(null);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState(false);

  const applyPreferences = useCallback((value: NotificationPreferences) => {
    setPreferences(value);
    setStatus("ready");
  }, []);

  useEffect(() => {
    let active = true;
    client
      .getPreferences(token)
      .then((value) => {
        if (active) {
          applyPreferences(value);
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
  }, [applyPreferences, client, token]);

  const load = useCallback(async () => {
    setStatus("loading");
    try {
      applyPreferences(await client.getPreferences(token));
    } catch {
      setStatus("error");
    }
  }, [applyPreferences, client, token]);

  const save = async (update: NotificationPreferencesUpdate) => {
    setSaving(true);
    setSaveError(false);
    try {
      setPreferences(await client.updatePreferences(token, update));
    } catch {
      setSaveError(true);
    } finally {
      setSaving(false);
    }
  };

  if (status === "loading") {
    return <StateView state="loading" title={t("notifications.loadingPreferences")} />;
  }

  if (status === "error" || preferences === null) {
    return (
      <StateView
        state="error"
        title={t("notifications.preferencesError")}
        description={t("notifications.errorBody")}
        actionLabel={t("notifications.retry")}
        onAction={load}
      />
    );
  }

  const quietStart = preferences.quiet_hours_start ?? "22:00";
  const quietEnd = preferences.quiet_hours_end ?? "07:00";
  const timeOptions = (value: string) => {
    const values = TIME_VALUES.includes(value) ? TIME_VALUES : [...TIME_VALUES, value].sort();
    return values.map((entry) => ({
      value: entry,
      label: formatTimeOfDay(entry, language),
    }));
  };

  return (
    <div className="space-y-4">
      {saving && (
        <p role="status" className="text-caption text-ink-3">
          {t("notifications.saving")}
        </p>
      )}

      {saveError && (
        <Banner tone="negative" title={t("notifications.saveError")}>
          {t("notifications.errorBody")}
        </Banner>
      )}

      <Card className="space-y-3">
        <Switch
          checked={preferences.quiet_hours_enabled}
          onChange={(enabled) =>
            void save(
              enabled
                ? {
                    quiet_hours_enabled: true,
                    quiet_hours_start: quietStart,
                    quiet_hours_end: quietEnd,
                  }
                : { quiet_hours_enabled: false },
            )
          }
          label={t("notifications.quietHours")}
          description={t("notifications.quietHoursBody")}
          disabled={saving}
        />
        {preferences.quiet_hours_enabled && (
          <div className="grid grid-cols-2 gap-3 border-t border-line pt-3">
            <Select
              label={t("notifications.quietHoursStart")}
              value={quietStart}
              options={timeOptions(quietStart)}
              onChange={(value) => void save({ quiet_hours_start: value })}
            />
            <Select
              label={t("notifications.quietHoursEnd")}
              value={quietEnd}
              options={timeOptions(quietEnd)}
              onChange={(value) => void save({ quiet_hours_end: value })}
            />
          </div>
        )}
        <p className="text-caption text-ink-3">{t("notifications.quietHoursCritical")}</p>
      </Card>

      {TYPE_GROUPS.map((group) => (
        <Card key={group.key} className="space-y-1">
          <h2 className="pb-1 text-headline text-ink-1">
            {t(`notifications.groups.${group.key}`)}
          </h2>
          {group.types.map((type) => (
            <Switch
              key={type}
              checked={preferences.types[type]}
              onChange={(checked) => void save({ types: { [type]: checked } })}
              label={t(`notifications.types.${type}.title`)}
              description={
                CRITICAL_TYPES.includes(type)
                  ? `${t(`notifications.types.${type}.body`)} · ${t("notifications.criticalHint")}`
                  : t(`notifications.types.${type}.body`)
              }
              disabled={saving}
            />
          ))}
        </Card>
      ))}
    </div>
  );
}
