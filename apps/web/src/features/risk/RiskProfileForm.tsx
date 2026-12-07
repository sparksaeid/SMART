/** Flat risk profile form with presets and platform-cap explanations. */

import { ShieldAlert } from "lucide-react";
import { useTranslation } from "react-i18next";

import { Banner } from "../../design/primitives/Banner";
import { Button } from "../../design/primitives/Button";
import { Card } from "../../design/primitives/Card";
import { Segmented } from "../../design/primitives/Segmented";
import { Select } from "../../design/primitives/Select";
import { Switch } from "../../design/primitives/Switch";
import { TextField } from "../../design/primitives/TextField";
import { CAPS, STANDARD, clampProfile, type RiskCaps, type RiskProfile } from "./types";

const SAFE: RiskProfile = {
  ...STANDARD,
  sizing_value: 0.5,
  max_risk_per_trade_pct: 0.5,
  max_total_open_risk_pct: 2,
  max_positions: 2,
  max_positions_per_symbol: 1,
  max_lots: 0.5,
  daily_loss_limit_pct: 2,
  weekly_loss_limit_pct: 4,
  max_drawdown_pct: 10,
  max_trades_per_day: 10,
  max_consecutive_losses: 2,
  max_spread_pips: 2,
  min_free_margin_pct: 30,
  margin_level_floor_pct: 200,
  friday_flat: true,
  preset: "safe",
};

const AGGRESSIVE: RiskProfile = {
  ...STANDARD,
  sizing_value: 2,
  max_risk_per_trade_pct: 2,
  max_total_open_risk_pct: 10,
  max_positions: 5,
  max_positions_per_symbol: 2,
  max_lots: 2,
  daily_loss_limit_pct: 10,
  weekly_loss_limit_pct: 20,
  max_drawdown_pct: 30,
  max_trades_per_day: 40,
  max_consecutive_losses: 5,
  max_spread_pips: 5,
  max_slippage_pips: 2,
  min_free_margin_pct: 10,
  margin_level_floor_pct: 120,
  preset: "aggressive",
};

const PRESETS: Record<string, RiskProfile> = {
  safe: SAFE,
  standard: STANDARD,
  aggressive: AGGRESSIVE,
};

const NUMBERS: { field: keyof RiskProfile; label: string }[] = [
  { field: "sizing_value", label: "risk.fields.sizingValue" },
  { field: "max_risk_per_trade_pct", label: "risk.fields.maxRisk" },
  { field: "max_total_open_risk_pct", label: "risk.fields.maxTotalRisk" },
  { field: "max_positions", label: "risk.fields.maxPositions" },
  { field: "max_positions_per_symbol", label: "risk.fields.maxPerSymbol" },
  { field: "max_lots", label: "risk.fields.maxLots" },
  { field: "daily_loss_limit_pct", label: "risk.fields.dailyLoss" },
  { field: "weekly_loss_limit_pct", label: "risk.fields.weeklyLoss" },
  { field: "max_drawdown_pct", label: "risk.fields.drawdown" },
  { field: "max_trades_per_day", label: "risk.fields.tradesPerDay" },
  { field: "max_consecutive_losses", label: "risk.fields.consecutive" },
  { field: "max_spread_pips", label: "risk.fields.spread" },
  { field: "max_slippage_pips", label: "risk.fields.slippage" },
  { field: "min_free_margin_pct", label: "risk.fields.freeMargin" },
  { field: "margin_level_floor_pct", label: "risk.fields.marginLevel" },
  { field: "min_stop_loss_pips", label: "risk.fields.minStop" },
  { field: "max_stop_loss_pips", label: "risk.fields.maxStop" },
];

const LABELS = Object.fromEntries(NUMBERS.map(({ field, label }) => [field, label])) as Partial<
  Record<keyof RiskProfile, string>
>;

interface RiskProfileFormProps {
  profile: RiskProfile;
  caps?: RiskCaps;
  onChange: (profile: RiskProfile) => void;
  onSave?: () => void;
  busy?: boolean;
  saved?: boolean;
}

export function RiskProfileForm({
  profile,
  caps = CAPS,
  onChange,
  onSave,
  busy = false,
  saved = false,
}: RiskProfileFormProps) {
  const { t } = useTranslation();
  const { clamps } = clampProfile(profile, caps);
  const set = <K extends keyof RiskProfile>(key: K, value: RiskProfile[K]) =>
    onChange({ ...profile, [key]: value });
  const symbols = (key: "allowed_symbols" | "blocked_symbols") => (value: string) =>
    set(
      key,
      value
        .split(",")
        .map((item) => item.trim().toUpperCase())
        .filter(Boolean),
    );

  return (
    <Card className="space-y-4">
      <div>
        <h2 className="text-headline text-ink-1">{t("risk.formTitle")}</h2>
        <p className="mt-1 text-caption text-ink-3">{t("risk.formBody")}</p>
      </div>

      <Segmented
        label={t("risk.preset")}
        value={profile.preset ?? "custom"}
        onChange={(key) => {
          const next = PRESETS[key];
          if (next) onChange({ ...next });
        }}
        options={Object.keys(PRESETS).map((key) => ({
          value: key,
          label: t(`risk.presets.${key}`),
        }))}
      />

      <Segmented
        label={t("risk.fields.sizingMode")}
        value={profile.sizing_mode}
        onChange={(value) => set("sizing_mode", value as RiskProfile["sizing_mode"])}
        options={(["risk_percent", "fixed_lots", "fixed_money"] as const).map((value) => ({
          value,
          label: t(`risk.sizingModes.${value}`),
        }))}
      />

      {NUMBERS.map(({ field, label }) => (
        <TextField
          key={field}
          label={t(label)}
          type="number"
          inputMode="decimal"
          value={String(profile[field])}
          onChange={(value) => onChange({ ...profile, [field]: Number(value) })}
        />
      ))}

      <Select
        label={t("risk.fields.lossAction")}
        value={profile.loss_action}
        onChange={(value) => set("loss_action", value as RiskProfile["loss_action"])}
        options={(["pause", "pause_day", "stop"] as const).map((value) => ({
          value,
          label: t(`risk.lossActions.${value}`),
        }))}
      />

      <Segmented
        label={t("risk.fields.direction")}
        value={profile.allowed_direction}
        onChange={(value) => set("allowed_direction", value as RiskProfile["allowed_direction"])}
        options={(["both", "long", "short"] as const).map((value) => ({
          value,
          label: t(`risk.directions.${value}`),
        }))}
      />

      <Switch
        checked={profile.require_stop_loss}
        onChange={(value) => set("require_stop_loss", value)}
        label={t("risk.fields.requireStop")}
      />
      <Switch
        checked={profile.profit_lock}
        onChange={(value) => set("profit_lock", value)}
        label={t("risk.fields.profitLock")}
      />
      <Switch
        checked={profile.friday_flat}
        onChange={(value) => set("friday_flat", value)}
        label={t("risk.fields.fridayFlat")}
      />
      <TextField
        label={t("risk.fields.fridayTime")}
        type="time"
        value={profile.friday_flat_time}
        onChange={(value) => set("friday_flat_time", value)}
      />
      <Switch
        checked={profile.weekend_flat}
        onChange={(value) => set("weekend_flat", value)}
        label={t("risk.fields.weekendFlat")}
      />

      <TextField
        label={t("risk.fields.allowedSymbols")}
        hint={t("risk.symbolsHint")}
        value={profile.allowed_symbols.join(", ")}
        onChange={symbols("allowed_symbols")}
        placeholder="EURUSD, GBPUSD"
        dir="ltr"
      />
      <TextField
        label={t("risk.fields.blockedSymbols")}
        hint={t("risk.symbolsHint")}
        value={profile.blocked_symbols.join(", ")}
        onChange={symbols("blocked_symbols")}
        placeholder="XAUUSD"
        dir="ltr"
      />

      {clamps.length > 0 && (
        <Banner tone="warning" title={t("risk.capTitle")}>
          <span className="flex items-start gap-2">
            <ShieldAlert size={16} className="mt-0.5 shrink-0" aria-hidden />
            <span>
              {t("risk.capBody")}
              <span className="mt-1 block" dir="ltr">
                {clamps
                  .map(
                    (clamp) =>
                      `${t(LABELS[clamp.field] ?? "risk.fields.maxRisk")}: ${clamp.requested} → ${clamp.effective}`,
                  )
                  .join(" · ")}
              </span>
            </span>
          </span>
        </Banner>
      )}

      {saved && <Banner tone="info" title={t("risk.saved")} />}
      {onSave && (
        <Button fullWidth disabled={busy} onClick={onSave}>
          {busy ? t("risk.saving") : t("risk.save")}
        </Button>
      )}
    </Card>
  );
}
