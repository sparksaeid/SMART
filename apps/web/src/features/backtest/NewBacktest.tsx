/** New backtest: instance, period, market, sizing, costs and submission. */

import { FlaskConical, Play } from "lucide-react";
import { useEffect, useId, useState } from "react";
import type { FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { EmptyState } from "../../design/EmptyState";
import { StateView } from "../../design/StateView";
import { Badge } from "../../design/primitives/Badge";
import { Banner } from "../../design/primitives/Banner";
import { Button } from "../../design/primitives/Button";
import { Card } from "../../design/primitives/Card";
import { Chip } from "../../design/primitives/Chip";
import { NumberStepper } from "../../design/primitives/NumberStepper";
import { Segmented } from "../../design/primitives/Segmented";
import { Select } from "../../design/primitives/Select";
import { ApiError } from "../../lib/api";
import type { StrategyInstance } from "../strategies/types";
import type { BacktestClient, BacktestSubmitResult, Period } from "./types";
import {
  MAX_BALANCE,
  MAX_LEVERAGE,
  MAX_RISK,
  MIN_BALANCE,
  MIN_LEVERAGE,
  MIN_RISK,
  useBacktestForm,
} from "./useBacktestForm";

const TIMEFRAMES = ["M15", "M30", "H1", "H4", "D1"];
const PERIODS: Period[] = ["1M", "3M", "6M", "1Y", "custom"];

interface NewBacktestProps {
  client: BacktestClient;
  token: string;
}

type LoadState = "loading" | "error" | "ready";

export function NewBacktest({ client, token }: NewBacktestProps) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const language = i18n.resolvedLanguage === "fa" ? "fa" : "en";
  const form = useBacktestForm();
  const [state, setState] = useState<LoadState>("loading");
  const [instances, setInstances] = useState<StrategyInstance[]>([]);
  const [reload, setReload] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState<BacktestSubmitResult | null>(null);
  const [serverError, setServerError] = useState<{ title: string; body: string } | null>(null);

  useEffect(() => {
    let active = true;
    client
      .listInstances(token)
      .then((response) => {
        if (active) {
          setInstances(response.items);
          setState("ready");
        }
      })
      .catch(() => {
        if (active) {
          setState("error");
        }
      });
    return () => {
      active = false;
    };
  }, [client, reload, token]);

  if (state === "loading") {
    return <StateView state="loading" title={t("backtest.loading")} />;
  }
  if (state === "error") {
    return (
      <StateView
        state="error"
        title={t("backtest.loadErrorTitle")}
        description={t("backtest.loadErrorBody")}
        actionLabel={t("backtest.retry")}
        onAction={() => {
          setState("loading");
          setReload((current) => current + 1);
        }}
      />
    );
  }
  if (instances.length === 0) {
    return (
      <Card>
        <EmptyState
          icon={<FlaskConical strokeWidth={1.25} aria-hidden />}
          title={t("backtest.noInstancesTitle")}
          description={t("backtest.noInstancesBody")}
          actionLabel={t("backtest.openStrategies")}
          onAction={() => navigate("/strategies")}
        />
      </Card>
    );
  }

  const selected = instances.find((item) => item.id === form.values.instanceId) ?? null;

  const chooseInstance = (value: string) => {
    const instance = instances.find((item) => item.id === value);
    if (instance) {
      form.chooseInstance(instance);
    } else {
      form.setField("instanceId", value);
    }
  };

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setServerError(null);
    const errors = form.validate();
    if (Object.values(errors).some(Boolean)) {
      return;
    }
    setSubmitting(true);
    try {
      const result = await client.submit(token, form.toPayload(crypto.randomUUID()));
      setSubmitted(result);
    } catch (error) {
      setServerError(describeError(error));
    } finally {
      setSubmitting(false);
    }
  };

  function describeError(error: unknown): { title: string; body: string } {
    if (error instanceof ApiError) {
      const reason = typeof error.details?.reason === "string" ? error.details.reason : null;
      if (reason === "insufficient_coverage") {
        const from = formatDetailDate(error.details?.available_from);
        const to = formatDetailDate(error.details?.available_to);
        return {
          title: t("backtest.errorCoverageTitle"),
          body:
            from && to
              ? t("backtest.errorCoverageBody", { from, to })
              : t("backtest.errorCoverageBodyUnknown"),
        };
      }
      if (reason === "concurrency_limit") {
        return {
          title: t("backtest.errorConcurrencyTitle"),
          body: t("backtest.errorConcurrencyBody"),
        };
      }
      if (reason === "daily_quota") {
        return { title: t("backtest.errorQuotaTitle"), body: t("backtest.errorQuotaBody") };
      }
      if (reason === "single_symbol_only") {
        return {
          title: t("backtest.errorSingleSymbolTitle"),
          body: t("backtest.errorSingleSymbolBody"),
        };
      }
    }
    return { title: t("backtest.errorSubmitTitle"), body: t("backtest.errorSubmitBody") };
  }

  function formatDetailDate(value: unknown): string | null {
    if (typeof value !== "string") {
      return null;
    }
    const parsed = new Date(value);
    if (Number.isNaN(parsed.getTime())) {
      return null;
    }
    return new Intl.DateTimeFormat(language === "fa" ? "fa-IR" : "en-GB", {
      day: "numeric",
      month: "short",
      year: "numeric",
      timeZone: "UTC",
    }).format(parsed);
  }

  if (submitted) {
    return (
      <div className="space-y-4">
        <Card className="space-y-3" role="status">
          <Badge tone={submitted.cached ? "accent" : "positive"}>
            {submitted.cached ? t("backtest.cachedBadge") : t("backtest.queuedBadge")}
          </Badge>
          <h1 className="text-title text-ink-1">
            {submitted.cached ? t("backtest.cachedTitle") : t("backtest.queuedTitle")}
          </h1>
          <p className="text-body text-ink-2">
            {submitted.cached ? t("backtest.cachedBody") : t("backtest.queuedBody")}
          </p>
          <div className="rounded-input bg-surface-2 px-3 py-2">
            <p className="text-caption text-ink-3">{t("backtest.runId")}</p>
            <p className="text-caption font-semibold text-ink-1" dir="ltr">
              {submitted.run_id}
            </p>
          </div>
        </Card>
        <Button fullWidth onClick={() => navigate(`/backtest/${submitted.run_id}`)}>
          {t("backtest.openRun")}
        </Button>
        <Button
          variant="secondary"
          fullWidth
          onClick={() => {
            setSubmitted(null);
            form.reset();
          }}
        >
          {t("backtest.newRun")}
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <header>
        <h1 className="text-title text-ink-1">{t("backtest.title")}</h1>
        <p className="mt-1 text-body text-ink-2">{t("backtest.subtitle")}</p>
      </header>

      <form className="space-y-4" aria-label={t("backtest.formLabel")} onSubmit={submit} noValidate>
        <Card className="space-y-3">
          <Select
            label={t("backtest.instanceLabel")}
            value={form.values.instanceId}
            onChange={chooseInstance}
            options={[
              { value: "", label: t("backtest.chooseInstance") },
              ...instances.map((instance) => ({
                value: instance.id,
                label: `${instance.name} · ${instance.timeframe}`,
              })),
            ]}
          />
          {selected && (
            <p className="text-caption text-ink-3">
              {t("backtest.instanceMeta", {
                symbols: selected.symbols.join(" · "),
                timeframe: selected.timeframe,
              })}
            </p>
          )}
          {form.errors.instanceId && (
            <p role="alert" className="text-caption text-negative">
              {t(`backtest.errors.${form.errors.instanceId}`)}
            </p>
          )}
        </Card>

        <Card className="space-y-3">
          <fieldset>
            <legend className="text-body font-medium text-ink-1">
              {t("backtest.periodLabel")}
            </legend>
            <div className="mt-2 flex flex-wrap gap-2">
              {PERIODS.map((period) => (
                <Chip
                  key={period}
                  selected={form.values.period === period}
                  onClick={() => form.setPeriod(period)}
                >
                  {t(`backtest.periods.${period}`)}
                </Chip>
              ))}
            </div>
          </fieldset>

          {form.values.period === "custom" ? (
            <div className="grid grid-cols-2 gap-3">
              <DateField
                label={t("backtest.start")}
                value={form.values.startDate}
                onChange={(value) => form.setField("startDate", value)}
              />
              <DateField
                label={t("backtest.end")}
                value={form.values.endDate}
                onChange={(value) => form.setField("endDate", value)}
              />
            </div>
          ) : (
            <p className="text-caption text-ink-3">
              {formatRange(form.values.startDate, form.values.endDate, language)}
            </p>
          )}
          {form.errors.range && (
            <p role="alert" className="text-caption text-negative">
              {t(`backtest.errors.${form.errors.range}`)}
            </p>
          )}
        </Card>

        <Card className="space-y-3">
          <fieldset>
            <legend className="text-body font-medium text-ink-1">
              {t("backtest.symbolLabel")}
            </legend>
            <div className="mt-2 flex flex-wrap gap-2">
              {(selected?.symbols ?? []).map((symbol) => (
                <Chip
                  key={symbol}
                  selected={form.values.symbol === symbol}
                  onClick={() => form.setField("symbol", symbol)}
                >
                  {symbol}
                </Chip>
              ))}
            </div>
          </fieldset>
          <Segmented
            label={t("backtest.timeframeLabel")}
            value={form.values.timeframe}
            onChange={(value) => form.setField("timeframe", value)}
            options={TIMEFRAMES.map((timeframe) => ({
              value: timeframe,
              label: timeframe,
            }))}
          />
        </Card>

        <Card className="space-y-2">
          <NumberStepper
            label={t("backtest.balance")}
            value={form.values.balance}
            min={MIN_BALANCE}
            max={MAX_BALANCE}
            step={1000}
            unit="USD"
            onChange={(value) => form.setField("balance", value)}
          />
          <NumberStepper
            label={t("backtest.leverage")}
            value={form.values.leverage}
            min={MIN_LEVERAGE}
            max={MAX_LEVERAGE}
            step={10}
            unit="×"
            onChange={(value) => form.setField("leverage", value)}
          />
          <NumberStepper
            label={t("backtest.risk")}
            value={form.values.risk}
            min={MIN_RISK}
            max={MAX_RISK}
            step={0.1}
            unit="%"
            onChange={(value) => form.setField("risk", value)}
          />
          {form.errors.balance && (
            <p role="alert" className="text-caption text-negative">
              {t(`backtest.errors.${form.errors.balance}`)}
            </p>
          )}
          {form.errors.leverage && (
            <p role="alert" className="text-caption text-negative">
              {t(`backtest.errors.${form.errors.leverage}`)}
            </p>
          )}
          {form.errors.risk && (
            <p role="alert" className="text-caption text-negative">
              {t(`backtest.errors.${form.errors.risk}`)}
            </p>
          )}
        </Card>

        <Card className="space-y-2">
          <h2 className="text-body font-semibold text-ink-1">{t("backtest.costsTitle")}</h2>
          <dl className="grid grid-cols-2 gap-2 text-caption">
            <dt className="text-ink-3">{t("backtest.costModel")}</dt>
            <dd className="text-end text-ink-1">v1</dd>
            <dt className="text-ink-3">{t("backtest.dataSource")}</dt>
            <dd className="text-end text-ink-1">{t("backtest.dataSourceValue")}</dd>
          </dl>
          <p className="text-caption text-ink-3">{t("backtest.costsBody")}</p>
        </Card>

        {serverError && (
          <Banner tone="negative" title={serverError.title}>
            {serverError.body}
          </Banner>
        )}

        <Button
          type="submit"
          size="lg"
          fullWidth
          disabled={submitting}
          leadingIcon={<Play size={18} className="rtl:-scale-x-100" aria-hidden />}
        >
          {submitting ? t("backtest.queuing") : t("backtest.run")}
        </Button>
      </form>
    </div>
  );
}

function DateField({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
}) {
  const id = useId();
  return (
    <div className="space-y-1">
      <label htmlFor={id} className="text-caption font-medium text-ink-2">
        {label}
      </label>
      <input
        id={id}
        type="date"
        dir="ltr"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="min-h-11 w-full rounded-input border border-line bg-surface-2 px-3 text-body text-ink-1 outline-none transition-colors hover:bg-surface-3"
      />
    </div>
  );
}

function formatRange(start: string, end: string, language: string): string {
  const format = (value: string) => {
    const date = new Date(`${value}T00:00:00Z`);
    if (Number.isNaN(date.getTime())) {
      return value;
    }
    return new Intl.DateTimeFormat(language === "fa" ? "fa-IR" : "en-GB", {
      day: "numeric",
      month: "short",
      year: "numeric",
      timeZone: "UTC",
    }).format(date);
  };
  return `${format(start)} — ${format(end)}`;
}
