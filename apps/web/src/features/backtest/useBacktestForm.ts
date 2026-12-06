/** Backtest form state, period ranges and validation. */

import { useState } from "react";

import type { BacktestFormValues, BacktestSubmitPayload, FieldErrors, Period } from "./types";

const PERIOD_MONTHS: Record<Exclude<Period, "custom">, number> = {
  "1M": 1,
  "3M": 3,
  "6M": 6,
  "1Y": 12,
};

export const MAX_BALANCE = 10_000_000;
export const MIN_BALANCE = 1;
export const MAX_LEVERAGE = 500;
export const MIN_LEVERAGE = 1;
export const MAX_RISK = 10;
export const MIN_RISK = 0.1;

export function isoDate(date: Date): string {
  return date.toISOString().slice(0, 10);
}

export function periodRange(
  period: Exclude<Period, "custom">,
  now: Date = new Date(),
): { startDate: string; endDate: string } {
  const end = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()));
  const start = new Date(end);
  start.setUTCMonth(start.getUTCMonth() - PERIOD_MONTHS[period]);
  return { startDate: isoDate(start), endDate: isoDate(end) };
}

function initialValues(period: Period = "1Y"): BacktestFormValues {
  return {
    instanceId: "",
    symbol: "",
    timeframe: "M15",
    period,
    startDate: "",
    endDate: "",
    balance: 10000,
    leverage: 100,
    risk: 1,
  };
}

function withRange(values: BacktestFormValues, period: Period): BacktestFormValues {
  if (period === "custom") {
    return { ...values, period };
  }
  return { ...values, period, ...periodRange(period) };
}

export function useBacktestForm() {
  const [values, setValues] = useState<BacktestFormValues>(() => withRange(initialValues(), "1Y"));
  const [errors, setErrors] = useState<FieldErrors>({});

  function clearError(field: keyof FieldErrors): void {
    setErrors((current) => ({ ...current, [field]: undefined }));
  }

  function setField<K extends keyof BacktestFormValues>(
    field: K,
    value: BacktestFormValues[K],
  ): void {
    setValues((current) => ({ ...current, [field]: value }));
    if (field === "instanceId") {
      clearError("instanceId");
    }
    if (field === "balance") {
      clearError("balance");
    }
    if (field === "leverage") {
      clearError("leverage");
    }
    if (field === "risk") {
      clearError("risk");
    }
    if (field === "startDate" || field === "endDate") {
      clearError("range");
    }
  }

  function setPeriod(period: Period): void {
    setValues((current) => withRange(current, period));
    clearError("range");
  }

  function chooseInstance(instance: { id: string; symbols: string[]; timeframe: string }): void {
    setValues((current) => ({
      ...current,
      instanceId: instance.id,
      symbol: instance.symbols[0] ?? "",
      timeframe: instance.timeframe || current.timeframe,
    }));
    clearError("instanceId");
  }

  function reset(): void {
    setValues(withRange(initialValues(), "1Y"));
    setErrors({});
  }

  function validate(): FieldErrors {
    const next: FieldErrors = {};
    if (!values.instanceId) {
      next.instanceId = "requiredInstance";
    }
    if (!values.symbol) {
      next.instanceId = next.instanceId ?? "requiredSymbol";
    }
    const start = new Date(`${values.startDate}T00:00:00Z`);
    const end = new Date(`${values.endDate}T23:59:59Z`);
    if (
      !values.startDate ||
      !values.endDate ||
      Number.isNaN(start.getTime()) ||
      Number.isNaN(end.getTime())
    ) {
      next.range = "requiredRange";
    } else if (end <= start) {
      next.range = "invalidRange";
    } else {
      const maxEnd = new Date(start);
      maxEnd.setUTCFullYear(maxEnd.getUTCFullYear() + 5);
      if (end > maxEnd) {
        next.range = "rangeTooLong";
      }
    }
    if (values.balance < MIN_BALANCE || values.balance > MAX_BALANCE) {
      next.balance = "balanceRange";
    }
    if (values.leverage < MIN_LEVERAGE || values.leverage > MAX_LEVERAGE) {
      next.leverage = "leverageRange";
    }
    if (values.risk < MIN_RISK || values.risk > MAX_RISK) {
      next.risk = "riskRange";
    }
    setErrors(next);
    return next;
  }

  function toPayload(idempotencyKey: string): BacktestSubmitPayload {
    return {
      instance_id: values.instanceId,
      symbols: [values.symbol],
      timeframe: values.timeframe,
      start: `${values.startDate}T00:00:00Z`,
      end: `${values.endDate}T23:59:59Z`,
      initial_balance: values.balance,
      leverage: values.leverage,
      risk_percent: values.risk,
      idempotency_key: idempotencyKey,
    };
  }

  return {
    values,
    errors,
    setField,
    setPeriod,
    chooseInstance,
    reset,
    validate,
    toPayload,
  };
}
