/** Risk profile form contracts matching the engine profile. */

export type SizingMode = "risk_percent" | "fixed_lots" | "fixed_money";
export type LossAction = "pause" | "pause_day" | "stop";
export type Direction = "both" | "long" | "short";

export interface RiskProfile {
  sizing_mode: SizingMode;
  sizing_value: number;
  max_risk_per_trade_pct: number;
  max_total_open_risk_pct: number;
  max_positions: number;
  max_positions_per_symbol: number;
  max_lots: number;
  daily_loss_limit_pct: number;
  weekly_loss_limit_pct: number;
  loss_action: LossAction;
  max_drawdown_pct: number;
  max_trades_per_day: number;
  max_consecutive_losses: number;
  max_spread_pips: number;
  max_slippage_pips: number;
  min_free_margin_pct: number;
  margin_level_floor_pct: number;
  allowed_symbols: string[];
  blocked_symbols: string[];
  allowed_direction: Direction;
  require_stop_loss: boolean;
  min_stop_loss_pips: number;
  max_stop_loss_pips: number;
  profit_lock: boolean;
  friday_flat: boolean;
  friday_flat_time: string;
  weekend_flat: boolean;
  preset: string | null;
}

export interface RiskCaps {
  max_risk_per_trade_pct: number;
  max_total_open_risk_pct: number;
  max_positions: number;
  max_positions_per_symbol: number;
  max_lots: number;
  max_daily_loss_limit_pct: number;
  max_weekly_loss_limit_pct: number;
  max_drawdown_pct: number;
  max_trades_per_day: number;
  max_consecutive_losses: number;
  max_spread_pips: number;
  max_slippage_pips: number;
  min_free_margin_pct: number;
  margin_level_floor_pct: number;
  min_stop_loss_pips: number;
  max_stop_loss_pips: number;
}

export interface Clamp {
  field: keyof RiskProfile;
  requested: number;
  effective: number;
}

export const CAPS: RiskCaps = {
  max_risk_per_trade_pct: 2,
  max_total_open_risk_pct: 10,
  max_positions: 5,
  max_positions_per_symbol: 2,
  max_lots: 2,
  max_daily_loss_limit_pct: 10,
  max_weekly_loss_limit_pct: 20,
  max_drawdown_pct: 30,
  max_trades_per_day: 40,
  max_consecutive_losses: 5,
  max_spread_pips: 5,
  max_slippage_pips: 2,
  min_free_margin_pct: 10,
  margin_level_floor_pct: 120,
  min_stop_loss_pips: 1,
  max_stop_loss_pips: 500,
};

export const STANDARD: RiskProfile = {
  sizing_mode: "risk_percent",
  sizing_value: 1,
  max_risk_per_trade_pct: 1,
  max_total_open_risk_pct: 5,
  max_positions: 3,
  max_positions_per_symbol: 1,
  max_lots: 1,
  daily_loss_limit_pct: 5,
  weekly_loss_limit_pct: 10,
  loss_action: "pause",
  max_drawdown_pct: 20,
  max_trades_per_day: 20,
  max_consecutive_losses: 3,
  max_spread_pips: 3,
  max_slippage_pips: 1,
  min_free_margin_pct: 20,
  margin_level_floor_pct: 150,
  allowed_symbols: [],
  blocked_symbols: [],
  allowed_direction: "both",
  require_stop_loss: true,
  min_stop_loss_pips: 5,
  max_stop_loss_pips: 200,
  profit_lock: false,
  friday_flat: false,
  friday_flat_time: "20:00",
  weekend_flat: true,
  preset: "standard",
};

export function clampProfile(profile: RiskProfile, caps: RiskCaps = CAPS) {
  const effective = { ...profile };
  const clamps: Clamp[] = [];
  const ceilings: [keyof RiskProfile, number][] = [
    ["max_risk_per_trade_pct", caps.max_risk_per_trade_pct],
    ["max_total_open_risk_pct", caps.max_total_open_risk_pct],
    ["max_positions", caps.max_positions],
    ["max_positions_per_symbol", caps.max_positions_per_symbol],
    ["max_lots", caps.max_lots],
    ["daily_loss_limit_pct", caps.max_daily_loss_limit_pct],
    ["weekly_loss_limit_pct", caps.max_weekly_loss_limit_pct],
    ["max_drawdown_pct", caps.max_drawdown_pct],
    ["max_trades_per_day", caps.max_trades_per_day],
    ["max_consecutive_losses", caps.max_consecutive_losses],
    ["max_spread_pips", caps.max_spread_pips],
    ["max_slippage_pips", caps.max_slippage_pips],
    ["max_stop_loss_pips", caps.max_stop_loss_pips],
  ];
  for (const [field, cap] of ceilings) {
    const requested = Number(effective[field]);
    if (requested > cap) {
      Object.assign(effective, { [field]: cap });
      clamps.push({ field, requested, effective: cap });
    }
  }
  const floors: [keyof RiskProfile, number][] = [
    ["min_free_margin_pct", caps.min_free_margin_pct],
    ["margin_level_floor_pct", caps.margin_level_floor_pct],
    ["min_stop_loss_pips", caps.min_stop_loss_pips],
  ];
  for (const [field, floor] of floors) {
    const requested = Number(effective[field]);
    if (requested < floor) {
      Object.assign(effective, { [field]: floor });
      clamps.push({ field, requested, effective: floor });
    }
  }
  if (effective.max_positions_per_symbol > effective.max_positions) {
    const requested = effective.max_positions_per_symbol;
    effective.max_positions_per_symbol = effective.max_positions;
    clamps.push({
      field: "max_positions_per_symbol",
      requested,
      effective: effective.max_positions,
    });
  }
  return { effective, clamps };
}
