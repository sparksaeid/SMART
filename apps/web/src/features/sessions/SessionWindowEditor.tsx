/** Per-weekday session window editor with block/close semantics. */

import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "../../design/primitives/Button";
import { Card } from "../../design/primitives/Card";
import { Segmented } from "../../design/primitives/Segmented";
import { Switch } from "../../design/primitives/Switch";
import { TextField } from "../../design/primitives/TextField";
import { DAY_KEYS, type SessionConfig, type SessionWindow } from "./types";

interface SessionWindowEditorProps {
  config: SessionConfig;
  onChange: (config: SessionConfig) => void;
}

const NEW_WINDOW: SessionWindow = { start: "09:00", end: "17:00", close_positions: false };

export function SessionWindowEditor({ config, onChange }: SessionWindowEditorProps) {
  const { t } = useTranslation();
  const [day, setDay] = useState("0");
  const selected = Number(day);
  const windows = config.windows[selected] ?? [];

  const update = (next: SessionWindow[]) => {
    const windowsByDay = { ...config.windows };
    if (next.length === 0) {
      delete windowsByDay[selected];
    } else {
      windowsByDay[selected] = next;
    }
    onChange({ ...config, windows: windowsByDay });
  };

  const change = (index: number, patch: Partial<SessionWindow>) => {
    update(
      windows.map((window, current) => (current === index ? { ...window, ...patch } : window)),
    );
  };

  return (
    <Card className="space-y-4">
      <div>
        <h2 className="text-headline text-ink-1">{t("sessions.editorTitle")}</h2>
        <p className="mt-1 text-caption text-ink-3">{t("sessions.editorBody")}</p>
      </div>

      <Segmented
        label={t("sessions.day")}
        value={day}
        onChange={setDay}
        options={DAY_KEYS.map((key, index) => ({
          value: String(index),
          label: t(`sessions.days.${key}`),
        }))}
      />

      {windows.length === 0 ? (
        <p className="rounded-card bg-surface-2 p-4 text-center text-body text-ink-3">
          {t("sessions.noWindows")}
        </p>
      ) : (
        <div className="space-y-3">
          {windows.map((window, index) => (
            <div key={index} className="space-y-2 rounded-card border border-line p-3">
              <div className="flex items-end gap-2">
                <div className="min-w-0 flex-1">
                  <TextField
                    label={t("sessions.start")}
                    type="time"
                    value={window.start}
                    onChange={(value) => change(index, { start: value })}
                  />
                </div>
                <div className="min-w-0 flex-1">
                  <TextField
                    label={t("sessions.end")}
                    type="time"
                    value={window.end}
                    onChange={(value) => change(index, { end: value })}
                  />
                </div>
              </div>
              <Switch
                checked={window.close_positions}
                onChange={(value) => change(index, { close_positions: value })}
                label={t("sessions.closePositions")}
                description={t("sessions.closePositionsHint")}
              />
              <Button
                variant="ghost"
                size="sm"
                leadingIcon={<Trash2 size={16} aria-hidden />}
                onClick={() => update(windows.filter((_, current) => current !== index))}
              >
                {t("sessions.remove")}
              </Button>
            </div>
          ))}
        </div>
      )}

      <Button
        variant="secondary"
        fullWidth
        leadingIcon={<Plus size={16} aria-hidden />}
        onClick={() => update([...windows, { ...NEW_WINDOW }])}
      >
        {t("sessions.addWindow")}
      </Button>
      <p className="text-caption text-ink-3">{t("sessions.fullDayHint")}</p>
    </Card>
  );
}
