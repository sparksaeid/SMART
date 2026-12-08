import { expect, test, type Page } from "@playwright/test";

const RUN_ID = "11111111-1111-4111-8111-111111111111";
const RUN_TWO = "22222222-2222-4222-8222-222222222222";

const USER = {
  id: "user-1",
  telegram_id: 9001,
  username: "e2e",
  language: "en",
  timezone: "UTC",
  theme: "dark",
  role: "user",
  plan: "free",
};

const INSTANCE = {
  id: "instance-1",
  name: "Smart 1.0.0",
  strategy_key: "smart",
  version: "1.0.0",
  params: { fast_ema: 20 },
  symbols: ["EURUSD"],
  timeframe: "M15",
  status: "draft",
  created_at: "2026-12-01T00:00:00Z",
};

const SUMMARY = {
  initial_balance: "10000",
  final_equity: "10133.77",
  net_profit: "133.77",
  return_pct: "1.3377",
  max_drawdown: "50",
  max_drawdown_pct: "0.5",
  sharpe: "1.2",
  sortino: "1.8",
  profit_factor: "1.6",
  expectancy: "8.918",
  win_rate: "53.3333",
  avg_win: "20",
  avg_loss: "-12",
  trade_count: 15,
  avg_holding_minutes: "90",
  exposure: "0.42",
  monthly: { "2025-01": "40", "2025-02": "93.77" },
  r_distribution: { "1..2": 4 },
  long: { trades: 8, wins: 5, net_pnl: "90", win_rate: "62.5" },
  short: { trades: 7, wins: 3, net_pnl: "43.77", win_rate: "42.86" },
  weekdays: { Monday: { trades: 5, wins: 3, net_pnl: "80", win_rate: "60" } },
  sessions: { london: { trades: 6, wins: 4, net_pnl: "95.5", win_rate: "66.67" } },
  final_balance: "10100",
  symbol: "EURUSD",
  timeframe: "M15",
  bars: 600,
};

const EQUITY = {
  points: [
    { time: "2025-01-01T00:00:00Z", equity: "10000" },
    { time: "2025-01-10T00:00:00Z", equity: "10050" },
    { time: "2025-02-01T00:00:00Z", equity: "10133.77" },
  ],
  total_points: 3,
  stride: 1,
  downsampled: false,
};

function status(id: string, net: string) {
  return {
    id,
    status: "done",
    progress: 100,
    simulated_at: "2025-02-01T00:00:00Z",
    summary: { ...SUMMARY, net_profit: net },
    error: null,
    data_version: "sha256:" + "c".repeat(64),
    created_at: "2026-12-01T00:00:00Z",
    started_at: "2026-12-01T00:00:05Z",
    finished_at: "2026-12-01T00:01:00Z",
  };
}

function result(id: string, net: string) {
  return {
    run_id: id,
    status: "done",
    schema_version: 2,
    summary: { ...SUMMARY, net_profit: net },
    data_version: "sha256:" + "c".repeat(64),
    equity: EQUITY,
    trades_total: 15,
    finished_at: "2026-12-01T00:01:00Z",
  };
}

const TRADES = {
  items: [
    {
      side: "buy",
      entry_time: "2025-01-02T10:00:00Z",
      exit_time: "2025-01-02T11:00:00Z",
      pnl: "10.5",
      r_multiple: "1.5",
      symbol: "EURUSD",
      entry_price: "1.1000",
      exit_price: "1.1007",
    },
  ],
  total: 1,
  next_cursor: null,
};

const CANDLES = {
  run_id: RUN_ID,
  symbol: "EURUSD",
  timeframe: "M15",
  candles: Array.from({ length: 60 }, (_, index) => {
    const base = 1.1 + index / 10000;
    return {
      time: new Date(Date.UTC(2025, 0, 2, 0, index * 15)).toISOString(),
      open: base.toFixed(5),
      high: (base + 0.0004).toFixed(5),
      low: (base - 0.0004).toFixed(5),
      close: (base + 0.0002).toFixed(5),
    };
  }),
  total_points: 300,
  stride: 8,
  downsampled: true,
};

function delta(first: string, second: string, change: string) {
  return { first, second, delta: change };
}

const COMPARE = {
  runs: [
    { run_id: RUN_ID, symbol: "EURUSD", timeframe: "M15" },
    { run_id: RUN_TWO, symbol: "EURUSD", timeframe: "H1" },
  ],
  deltas: {
    net_profit: delta("133.77", "60", "-73.77"),
    return_pct: delta("1.3377", "0.6", "-0.7377"),
    max_drawdown_pct: delta("0.5", "1.2", "0.7"),
    sharpe: delta("1.2", "0.9", "-0.3"),
    sortino: delta("1.8", "1.2", "-0.6"),
    profit_factor: delta("1.6", "1.3", "-0.3"),
    win_rate: delta("53.3333", "48", "-5.3333"),
    expectancy: delta("8.918", "4", "-4.918"),
    trade_count: delta("15", "8", "-7"),
  },
};

function consent(language: string) {
  return {
    kind: "risk_disclosure",
    version: "1.0.0",
    language,
    text: "Risk disclosure",
    text_hash: "sha256:" + "a".repeat(64),
    accepted: true,
    accepted_at: "2026-12-01T00:00:00Z",
  };
}

async function mockApi(page: Page, theme: "dark" | "light") {
  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    const method = request.method();
    const json = (body: unknown) =>
      route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(body),
      });

    if (path === "/api/v1/auth/telegram") {
      return json({
        access_token: "e2e-token",
        token_type: "bearer",
        expires_in: 900,
        user: { ...USER, theme },
      });
    }
    if (path === "/api/v1/consent") {
      return json(consent(url.searchParams.get("language") ?? "en"));
    }
    if (path === "/api/v1/me") {
      return json(USER);
    }
    if (path === "/api/v1/instances") {
      return json({ items: [INSTANCE] });
    }
    if (path === "/api/v1/backtests/compare") {
      return json(COMPARE);
    }
    if (path === "/api/v1/backtests") {
      if (method === "GET") {
        return json({
          items: [status(RUN_ID, "133.77"), status(RUN_TWO, "60")],
          next_cursor: null,
        });
      }
      return json({
        run_id: RUN_ID,
        status: "done",
        cached: true,
        cache_key: "sha256:" + "b".repeat(64),
        summary: SUMMARY,
      });
    }
    if (path === `/api/v1/backtests/${RUN_ID}/result`) {
      return json(result(RUN_ID, "133.77"));
    }
    if (path === `/api/v1/backtests/${RUN_TWO}/result`) {
      return json(result(RUN_TWO, "60"));
    }
    if (path.endsWith("/trades")) {
      return json(TRADES);
    }
    if (path.endsWith("/candles")) {
      return json(CANDLES);
    }
    if (path === `/api/v1/backtests/${RUN_ID}`) {
      return json(status(RUN_ID, "133.77"));
    }
    return json({});
  });
}

const COPY = {
  en: {
    newTitle: "New backtest",
    instance: "Strategy instance",
    run: "Run backtest",
    cached: "Cached result ready",
    openRun: "Open run",
    done: "Backtest finished",
    openResult: "Open result",
    net: "Net profit",
    compare: "Compare runs",
    compareShort: "Compare",
    delta: "Metric deltas",
    chart: "Normalized equity comparison",
  },
  fa: {
    newTitle: "بک‌تست جدید",
    instance: "نمونهٔ استراتژی",
    run: "اجرای بک‌تست",
    cached: "نتیجهٔ ذخیره‌شده آماده است",
    openRun: "باز کردن اجرا",
    done: "بک‌تست تمام شد",
    openResult: "باز کردن نتیجه",
    net: "سود خالص",
    compare: "مقایسهٔ اجراها",
    compareShort: "مقایسه",
    delta: "اختلاف متریک‌ها",
    chart: "مقایسهٔ سرمایهٔ نرمال‌شده",
  },
} as const;

for (const width of [360, 430] as const) {
  for (const language of ["en", "fa"] as const) {
    for (const theme of ["dark", "light"] as const) {
      test(`${language}-${theme}-${width}: setup -> result -> compare`, async ({ page }) => {
        await page.setViewportSize({ width, height: width === 360 ? 800 : 932 });
        const errors: string[] = [];
        page.on("pageerror", (error) => errors.push(error.message));
        page.on("requestfailed", (request) => {
          if (!request.url().includes("telegram.org")) {
            errors.push(`${request.url()} ${request.failure()?.errorText ?? "failed"}`);
          }
        });
        page.on("console", (message) => {
          const fromTelegram = message.location().url.includes("telegram.org");
          if (message.type() === "error" && !fromTelegram) {
            errors.push(message.text());
          }
        });
        await page.addInitScript(
          (value) => window.localStorage.setItem("smart.language", value),
          language,
        );
        await mockApi(page, theme);
        const copy = COPY[language];

        await page.goto("/backtest");
        await expect(page.getByRole("heading", { name: copy.newTitle })).toBeVisible();
        await page.getByLabel(copy.instance).selectOption(INSTANCE.id);
        await page.getByRole("button", { name: copy.run }).click();
        await expect(page.getByText(copy.cached)).toBeVisible();
        await page.getByRole("button", { name: copy.openRun }).click();

        await expect(page.getByText(copy.done)).toBeVisible();
        await page.getByRole("button", { name: copy.openResult }).click();
        await expect(page.getByText(copy.net, { exact: true })).toBeVisible();
        await expect(
          page.getByRole("img", {
            name: /price chart with trade markers|نمودار قیمت با نشانه‌های معامله/i,
          }),
        ).toBeVisible();
        await expect(
          page.getByText(/Showing 60 of 300 candles|نمایش ۶۰ از ۳۰۰ کندل/),
        ).toBeVisible();
        await page.evaluate(() => window.scrollTo(0, 0));
        await page.screenshot({
          path: `../../docs/design/p5-${language}-${theme}-${width}-result.png`,
          fullPage: true,
        });

        await page.getByRole("button", { name: copy.compareShort }).click();
        await expect(page.getByRole("heading", { name: copy.compare })).toBeVisible();
        await page.getByRole("button", { name: new RegExp(`#${RUN_TWO.slice(0, 8)}`) }).click();
        await page.getByRole("button", { name: copy.compare }).click();

        await expect(page.getByText(copy.delta)).toBeVisible();
        await expect(page.getByRole("img", { name: copy.chart })).toBeVisible();
        await page.evaluate(() => window.scrollTo(0, 0));
        await page.screenshot({
          path: `../../docs/design/p5-${language}-${theme}-${width}-compare.png`,
          fullPage: true,
        });
        if (language === "fa") {
          await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
        }
        expect(errors).toEqual([]);
      });
    }
  }
}
