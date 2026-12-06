import { Search } from "lucide-react";
import { useId, useState } from "react";
import { useTranslation } from "react-i18next";

import { cx } from "../../lib/cx";
import { Banner } from "../primitives/Banner";
import { Button } from "../primitives/Button";
import { Card } from "../primitives/Card";
import { Chip } from "../primitives/Chip";
import { SchemaField } from "./fields";
import type { Language, ParamValue, Params, ParamsSchema, SchemaPreset } from "./types";
import { localizedText } from "./types";
import { useSchemaForm } from "./useSchemaForm";

export interface SchemaFormProps {
  schema: ParamsSchema;
  initialValues?: Params;
  presets?: SchemaPreset[];
  onSubmit: (values: Params) => void | Promise<void>;
  onBacktest?: (values: Params) => void;
  saving?: boolean;
  className?: string;
}

export function SchemaForm({
  schema,
  initialValues,
  presets = [],
  onSubmit,
  onBacktest,
  saving = false,
  className,
}: SchemaFormProps) {
  const { t, i18n } = useTranslation();
  const language: Language = i18n.resolvedLanguage === "fa" ? "fa" : "en";
  const formId = useId();
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState(false);
  const [showDiff, setShowDiff] = useState(false);
  const state = useSchemaForm({ schema, initialValues, presets });
  const busy = saving || submitting;

  const query = state.search.trim().toLowerCase();
  const entries = Object.entries(schema.properties).filter(([, property]) => {
    if (!query) {
      return true;
    }
    const text = localizedText(property, language);
    return (
      text.title.toLowerCase().includes(query) || text.description.toLowerCase().includes(query)
    );
  });

  const submit = async () => {
    if (!state.isValid || state.diff.length === 0 || busy) {
      return;
    }
    setSubmitting(true);
    setSubmitError(false);
    try {
      await onSubmit(state.values);
    } catch {
      setSubmitError(true);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form
      id={formId}
      noValidate
      aria-busy={busy}
      onSubmit={(event) => {
        event.preventDefault();
        void submit();
      }}
      className={cx("space-y-4", className)}
    >
      <div className="space-y-3">
        <div className="relative">
          <label htmlFor={`${formId}-search`} className="sr-only">
            {t("schemaForm.search")}
          </label>
          <Search
            size={16}
            className="pointer-events-none absolute start-3 top-1/2 -translate-y-1/2 text-ink-3"
            aria-hidden
          />
          <input
            id={`${formId}-search`}
            type="search"
            value={state.search}
            placeholder={t("schemaForm.searchPlaceholder")}
            onChange={(event) => state.setSearch(event.target.value)}
            className="min-h-11 w-full rounded-input border border-line bg-surface-2 px-3 ps-10 text-body text-ink-1 outline-none transition-colors hover:bg-surface-3"
          />
        </div>

        {(presets.length > 0 || state.diff.length > 0) && (
          <div className="flex flex-wrap items-center gap-2">
            {presets.length > 0 && (
              <span className="text-caption font-medium text-ink-3">{t("schemaForm.presets")}</span>
            )}
            {presets.map((preset) => (
              <Chip key={preset.name} onClick={() => state.applyPreset(preset)}>
                {preset.name}
              </Chip>
            ))}
            {state.diff.length > 0 && (
              <Chip selected={showDiff} onClick={() => setShowDiff((current) => !current)}>
                {t("schemaForm.changes", { count: state.diff.length })}
              </Chip>
            )}
          </div>
        )}
      </div>

      {submitError && (
        <Banner tone="negative" title={t("schemaForm.errorSave")}>
          {t("schemaForm.errorSaveBody")}
        </Banner>
      )}

      {showDiff && state.diff.length > 0 && (
        <Card className="space-y-2">
          <p className="text-caption font-semibold text-ink-1">{t("schemaForm.diffTitle")}</p>
          {state.diff.map((name) => (
            <div key={name} className="flex items-start justify-between gap-3 text-caption">
              <span className="text-ink-2">
                {localizedText(schema.properties[name], language).title}
              </span>
              <span className="text-end tabular-nums text-ink-3">
                {displayValue(state.baseline[name], t)} → {displayValue(state.values[name], t)}
              </span>
            </div>
          ))}
        </Card>
      )}

      {entries.length === 0 ? (
        <div className="rounded-card border border-dashed border-line px-4 py-10 text-center">
          <p className="text-body font-medium text-ink-1">{t("schemaForm.empty")}</p>
          <p className="mt-1 text-caption text-ink-3">{t("schemaForm.emptyBody")}</p>
        </div>
      ) : (
        <Card padded={false} className="divide-y divide-line">
          {entries.map(([name, property]) => {
            const text = localizedText(property, language);
            return (
              <SchemaField
                key={name}
                name={name}
                property={property}
                value={state.values[name]}
                label={text.title}
                description={text.description}
                language={language}
                dirty={state.diff.includes(name)}
                error={state.errors[name]}
                onChange={(value) => state.setValue(name, value)}
                onReset={() => state.setValue(name, state.baseline[name])}
              />
            );
          })}
        </Card>
      )}

      <div className="sticky bottom-0 z-10 -mx-4 border-t border-line bg-bg px-4 pb-3 pt-3">
        <div className="flex items-center gap-2">
          {onBacktest && (
            <Button
              variant="secondary"
              disabled={!state.isValid || busy}
              onClick={() => onBacktest(state.values)}
            >
              {t("schemaForm.backtest")}
            </Button>
          )}
          <Button
            variant="secondary"
            disabled={state.diff.length === 0 || busy}
            onClick={state.reset}
          >
            {t("schemaForm.reset")}
          </Button>
          <Button
            type="submit"
            className="flex-1"
            disabled={!state.isValid || state.diff.length === 0 || busy}
          >
            {busy ? t("schemaForm.saving") : t("schemaForm.save")}
          </Button>
        </div>
      </div>
    </form>
  );
}

function displayValue(value: ParamValue | undefined, t: (key: string) => string): string {
  if (value === undefined) {
    return "—";
  }
  if (typeof value === "boolean") {
    return value ? t("schemaForm.on") : t("schemaForm.off");
  }
  if (Array.isArray(value)) {
    return value.length > 0 ? value.join(", ") : "—";
  }
  if (typeof value === "object") {
    return `${value.start}–${value.end}`;
  }
  return String(value);
}
