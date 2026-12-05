/** App settings, data export and account deletion. */

import {
  Bell,
  ChevronRight,
  Download,
  FileJson,
  FileSpreadsheet,
  Info,
  Trash2,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { StateView } from "../../design/StateView";
import { Banner } from "../../design/primitives/Banner";
import { Button } from "../../design/primitives/Button";
import { Card } from "../../design/primitives/Card";
import { ListRow } from "../../design/primitives/ListRow";
import { Segmented } from "../../design/primitives/Segmented";
import { Select } from "../../design/primitives/Select";
import { Switch } from "../../design/primitives/Switch";
import type { AuthUser } from "../auth/types";
import { setHapticsEnabled } from "../../lib/haptics";
import { setLanguage, type Language } from "../../lib/i18n";
import { setNumberFormat } from "../../lib/numberFormat";
import { applyTheme, type Theme } from "../../lib/theme";
import type { AppSettings, SettingsClient, SettingsUpdate } from "./types";

const TIMEZONES = [
  "UTC",
  "Asia/Tehran",
  "Europe/London",
  "Europe/Berlin",
  "America/New_York",
  "America/Chicago",
  "America/Los_Angeles",
  "Asia/Dubai",
  "Asia/Tokyo",
  "Asia/Singapore",
  "Australia/Sydney",
];

export interface SettingsScreenProps {
  client: SettingsClient;
  token: string;
  onUserUpdated?: (patch: Partial<AuthUser>) => void;
}

type Status = "loading" | "ready" | "error";

export function SettingsScreen({ client, token, onUserUpdated }: SettingsScreenProps) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const uiLanguage: Language = i18n.resolvedLanguage === "fa" ? "fa" : "en";
  const [status, setStatus] = useState<Status>("loading");
  const [settings, setSettings] = useState<AppSettings | null>(null);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState(false);
  const [exporting, setExporting] = useState<"json" | "csv" | null>(null);
  const [confirm, setConfirm] = useState("");
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState(false);
  const [deleted, setDeleted] = useState(false);

  const apply = useCallback((value: AppSettings) => {
    setSettings(value);
    setStatus("ready");
    applyTheme(value.theme);
    setHapticsEnabled(value.haptics_enabled);
    setNumberFormat(value.number_format);
  }, []);

  useEffect(() => {
    let active = true;
    client
      .get(token)
      .then((value) => {
        if (active) {
          apply(value);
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
  }, [apply, client, token]);

  const load = useCallback(async () => {
    setStatus("loading");
    try {
      apply(await client.get(token));
    } catch {
      setStatus("error");
    }
  }, [apply, client, token]);

  const update = async (patch: SettingsUpdate) => {
    setSaving(true);
    setSaveError(false);
    try {
      const next = await client.update(token, patch);
      apply(next);
      if (patch.language) {
        setLanguage(patch.language);
      }
      onUserUpdated?.({
        ...(patch.language ? { language: patch.language } : {}),
        ...(patch.timezone ? { timezone: patch.timezone } : {}),
        ...(patch.theme ? { theme: patch.theme } : {}),
      });
    } catch {
      setSaveError(true);
    } finally {
      setSaving(false);
    }
  };

  const download = async (format: "json" | "csv") => {
    setExporting(format);
    setSaveError(false);
    try {
      const blob = await client.exportData(token, format);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = format === "csv" ? "smart-export.zip" : "smart-export.json";
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch {
      setSaveError(true);
    } finally {
      setExporting(null);
    }
  };

  const removeAccount = async () => {
    if (confirm !== t("settings.deleteConfirmWord")) {
      return;
    }
    setDeleting(true);
    setDeleteError(false);
    try {
      await client.deleteAccount(token);
      setDeleted(true);
    } catch {
      setDeleteError(true);
    } finally {
      setDeleting(false);
    }
  };

  if (deleted) {
    return (
      <StateView
        state="forbidden"
        title={t("settings.deletedTitle")}
        description={t("settings.deletedBody")}
      />
    );
  }

  if (status === "loading") {
    return <StateView state="loading" title={t("settings.loading")} />;
  }

  if (status === "error" || settings === null) {
    return (
      <StateView
        state="error"
        title={t("settings.error")}
        description={t("settings.errorBody")}
        actionLabel={t("settings.retry")}
        onAction={load}
      />
    );
  }

  const timezoneValues = TIMEZONES.includes(settings.timezone)
    ? TIMEZONES
    : [settings.timezone, ...TIMEZONES];
  const timezoneOptions = timezoneValues.map((value) => ({ value, label: value }));

  return (
    <div className="space-y-4">
      {saving && (
        <p role="status" className="text-caption text-ink-3">
          {t("settings.saving")}
        </p>
      )}
      {saveError && (
        <Banner tone="negative" title={t("settings.saveError")}>
          {t("settings.errorBody")}
        </Banner>
      )}

      <Card className="space-y-4">
        <h2 className="text-headline text-ink-1">{t("settings.preferences")}</h2>
        <Segmented
          label={t("settings.language")}
          value={uiLanguage}
          options={[
            { value: "en", label: t("language.english") },
            { value: "fa", label: t("language.persian") },
          ]}
          onChange={(value) => void update({ language: value as Language })}
        />
        <Select
          label={t("settings.timezone")}
          value={settings.timezone}
          options={timezoneOptions}
          onChange={(value) => void update({ timezone: value })}
        />
        <div className="space-y-2">
          <p className="text-body font-medium text-ink-1">{t("settings.theme")}</p>
          <Segmented
            label={t("settings.theme")}
            value={settings.theme}
            options={[
              { value: "auto", label: t("settings.themeAuto") },
              { value: "dark", label: t("settings.themeDark") },
              { value: "light", label: t("settings.themeLight") },
            ]}
            onChange={(value) => void update({ theme: value as Theme })}
          />
        </div>
        <Switch
          checked={settings.haptics_enabled}
          onChange={(checked) => void update({ haptics_enabled: checked })}
          label={t("settings.haptics")}
          description={t("settings.hapticsHint")}
          disabled={saving}
        />
        <div className="space-y-2">
          <p className="text-body font-medium text-ink-1">{t("settings.numberFormat")}</p>
          <Segmented
            label={t("settings.numberFormat")}
            value={settings.number_format}
            options={[
              { value: "locale", label: t("settings.numberFormatLocale") },
              { value: "latin", label: t("settings.numberFormatLatin") },
            ]}
            onChange={(value) => void update({ number_format: value as "locale" | "latin" })}
          />
        </div>
      </Card>

      <Card padded={false} className="px-4">
        <ListRow
          title={t("notifications.preferences")}
          subtitle={t("settings.notificationsHint")}
          leading={<Bell size={18} className="text-ink-2" aria-hidden />}
          trailing={<ChevronRight size={18} className="rtl:-scale-x-100" aria-hidden />}
          onClick={() => navigate("/notifications/preferences")}
        />
        <ListRow
          title={t("settings.aboutTitle")}
          subtitle={t("settings.aboutHint")}
          leading={<Info size={18} className="text-ink-2" aria-hidden />}
          trailing={<ChevronRight size={18} className="rtl:-scale-x-100" aria-hidden />}
          onClick={() => navigate("/settings/about")}
        />
      </Card>

      <Card className="space-y-3">
        <h2 className="text-headline text-ink-1">{t("settings.data")}</h2>
        <p className="text-body text-ink-2">{t("settings.exportBody")}</p>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="secondary"
            disabled={exporting !== null}
            onClick={() => void download("json")}
            leadingIcon={<FileJson size={18} aria-hidden />}
          >
            {t("settings.exportJson")}
          </Button>
          <Button
            variant="secondary"
            disabled={exporting !== null}
            onClick={() => void download("csv")}
            leadingIcon={<FileSpreadsheet size={18} aria-hidden />}
          >
            {t("settings.exportCsv")}
          </Button>
        </div>
      </Card>

      <Card className="space-y-3 border-negative/40">
        <h2 className="text-headline text-negative">{t("settings.deleteTitle")}</h2>
        <p className="text-body text-ink-2">{t("settings.deleteBody")}</p>
        <Banner tone="negative" title={t("settings.deleteWarning")}>
          {t("settings.deleteHint", { word: t("settings.deleteConfirmWord") })}
        </Banner>
        <label className="block text-caption text-ink-3">
          <span>{t("settings.deleteConfirmLabel")}</span>
          <input
            value={confirm}
            onChange={(event) => setConfirm(event.target.value)}
            autoComplete="off"
            className="mt-1 min-h-11 w-full rounded-input border border-line bg-surface-2 px-3 text-body text-ink-1"
          />
        </label>
        {deleteError && (
          <Banner tone="negative" title={t("settings.deleteError")}>
            {t("settings.errorBody")}
          </Banner>
        )}
        <Button
          variant="danger"
          disabled={confirm !== t("settings.deleteConfirmWord") || deleting}
          onClick={() => void removeAccount()}
          leadingIcon={<Trash2 size={18} aria-hidden />}
        >
          {deleting ? t("settings.deleting") : t("settings.deleteButton")}
        </Button>
      </Card>

      <Card className="flex items-center gap-2">
        <Download size={16} className="text-ink-3" aria-hidden />
        <p className="text-caption text-ink-3">{t("settings.exportHint")}</p>
      </Card>
    </div>
  );
}
