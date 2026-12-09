import { expect, test, type Page } from "@playwright/test";

const USER = {
  id: "user-1",
  telegram_id: 7611,
  username: "config-e2e",
  language: "en",
  timezone: "UTC",
  theme: "dark",
  role: "user",
  plan: "free",
};

const RISK = {
  sizing_mode: "risk_percent",
  sizing_value: "1",
  max_risk_per_trade_pct: "1",
  max_total_open_risk_pct: "5",
  max_positions: 3,
  max_positions_per_symbol: 1,
  max_lots: "1",
  daily_loss_limit_pct: "5",
  weekly_loss_limit_pct: "10",
  loss_action: "pause",
  max_drawdown_pct: "20",
  max_trades_per_day: 20,
  max_consecutive_losses: 3,
  max_spread_pips: "3",
  max_slippage_pips: "1",
  min_free_margin_pct: "20",
  margin_level_floor_pct: "150",
  allowed_symbols: [],
  blocked_symbols: [],
  allowed_direction: "both",
  require_stop_loss: true,
  min_stop_loss_pips: "5",
  max_stop_loss_pips: "200",
  profit_lock: false,
  friday_flat: false,
  friday_flat_time: "20:00",
  weekend_flat: true,
  preset: null,
};

const CAPS = {
  max_risk_per_trade_pct: "2",
  max_total_open_risk_pct: "10",
  max_positions: 5,
  max_positions_per_symbol: 2,
  max_lots: "2",
  max_daily_loss_limit_pct: "10",
  max_weekly_loss_limit_pct: "20",
  max_drawdown_pct: "30",
  max_trades_per_day: 40,
  max_consecutive_losses: 5,
  max_spread_pips: "5",
  max_slippage_pips: "2",
  min_free_margin_pct: "10",
  margin_level_floor_pct: "120",
  min_stop_loss_pips: "1",
  max_stop_loss_pips: "500",
};

async function mock(page: Page, writes: Record<string, unknown>[]) {
  await page.route("**/api/v1/**", async (route) => {
    const url = new URL(route.request().url());
    const json = (body: unknown) =>
      route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(body) });
    if (url.pathname === "/api/v1/auth/telegram") {
      return json({ access_token: "e2e", token_type: "bearer", expires_in: 900, user: USER });
    }
    if (url.pathname === "/api/v1/consent") {
      return json({
        kind: "risk_disclosure",
        version: "1.0.0",
        language: "en",
        text: "Risk disclosure",
        text_hash: "sha256:" + "a".repeat(64),
        accepted: true,
        accepted_at: "2026-12-01T00:00:00Z",
      });
    }
    if (url.pathname === "/api/v1/me") return json(USER);
    if (url.pathname === "/api/v1/instances") {
      return json({
        items: [
          {
            id: "i1",
            name: "Smart EURUSD",
            mode: "paper",
            paper_status: "stopped",
            symbols: ["EURUSD"],
            timeframe: "M15",
          },
        ],
      });
    }
    if (url.pathname === "/api/v1/instances/i1/config") {
      if (route.request().method() === "PUT") {
        const body = route.request().postDataJSON() as Record<string, unknown>;
        writes.push(body);
      }
      return json({
        risk_profile: RISK,
        session_config: { timezone: "Europe/London", windows: {} },
        news_config: {
          enabled: true,
          impacts: ["high"],
          minutes_before: 30,
          minutes_after: 30,
          protect_open_positions: false,
          currencies: [],
          symbols: [],
        },
        caps: CAPS,
        clamped: [],
      });
    }
    return json({ items: [] });
  });
}

test("risk profile loads and saves for the selected instance", async ({ page }) => {
  const writes: Record<string, unknown>[] = [];
  await mock(page, writes);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/risk");
  await expect(page.getByRole("heading", { name: "Risk profile" })).toBeVisible();
  await expect(page.getByLabel("Strategy instance")).toHaveValue("i1");
  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(page.getByText("Risk profile saved locally")).toBeVisible();
  expect(writes).toHaveLength(1);
  expect(writes[0]).toHaveProperty("risk_profile");
});
