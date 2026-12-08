import { expect, test, type Page } from "@playwright/test";

const ACCOUNT_ID = "33333333-3333-4333-8333-333333333333";

const USER = {
  id: "user-1",
  telegram_id: 9101,
  username: "accounts-e2e",
  language: "en",
  timezone: "UTC",
  theme: "dark",
  role: "user",
  plan: "free",
};

const ACCOUNT = {
  id: ACCOUNT_ID,
  broker: "aron",
  server: "AronMarkets-Demo",
  login_masked: "••••5678",
  access_level: "investor",
  mode: "monitor",
  status: "connected",
  last_sync_at: "2026-12-07T09:00:00Z",
  created_at: "2026-12-07T09:00:00Z",
};

const VALIDATION = {
  broker: "aron",
  server: "AronMarkets-Demo",
  login_masked: "••••5678",
  currency: "USD",
  balance: "1000.00",
  equity: "1001.50",
  margin_used: "100.00",
  free_margin: "901.50",
  leverage: 100,
  trade_allowed: false,
};

const DETAIL = {
  ...ACCOUNT,
  snapshot: {
    currency: "USD",
    balance: "1000.00",
    equity: "1001.50",
    margin_used: "100.00",
    free_margin: "901.50",
    leverage: 100,
    trade_allowed: false,
    as_of: "2026-12-07T09:00:00Z",
  },
};

const HISTORY = {
  items: [
    {
      deal_id: "d1",
      position_id: "p1",
      symbol: "EURUSD",
      side: "buy",
      volume: "0.01",
      price: "1.08310",
      profit: "10.00",
      commission: "-0.20",
      swap: "0",
      entry: "out",
      source: "smart",
      result: "win",
      closed_at: "2026-12-05T09:00:00Z",
    },
  ],
  next_cursor: null,
};

const STATS = {
  pnl_today: "-20",
  pnl_week: "100",
  pnl_month: "100",
  total_trades: 5,
  wins: 2,
  losses: 2,
  breakeven: 1,
  win_rate: "0.4000",
  profit_factor: "2.6667",
  avg_r: "0.4000",
  max_drawdown: "40",
  best_trade: "100",
  worst_trade: "-40",
  calendar: [
    { day: "2026-12-01", profit: "100", trades: 1 },
    { day: "2026-12-02", profit: "-40", trades: 1 },
    { day: "2026-12-03", profit: "60", trades: 1 },
  ],
  as_of: "2026-12-07T09:00:00Z",
};

const POSITION_UPDATE = {
  type: "account",
  balance: "1000.00",
  equity: "1001.50",
  margin_used: "100.00",
  free_margin: "901.50",
  floating_pnl: "1.50",
  currency: "USD",
  leverage: 100,
  trade_allowed: false,
  positions: [
    {
      position_id: "47572437",
      symbol: "EURUSD",
      side: "buy",
      volume: "0.01",
      open_price: "1.08299",
      current_price: "1.08310",
      stop_loss: null,
      take_profit: "1.09",
      floating_pnl: "0.11",
      opened_at: "2026-12-07T08:34:00Z",
    },
  ],
  as_of: "2026-12-07T09:00:00Z",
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
  let deleted = false;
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
    if (path === "/api/v1/accounts/validate") {
      return json(VALIDATION);
    }
    if (path === "/api/v1/accounts" && method === "POST") {
      return route.fulfill({
        status: 201,
        contentType: "application/json",
        body: JSON.stringify(ACCOUNT),
      });
    }
    if (path === "/api/v1/accounts" && method === "GET") {
      return json({ items: deleted ? [] : [ACCOUNT] });
    }
    if (path === `/api/v1/accounts/${ACCOUNT_ID}` && method === "DELETE") {
      deleted = true;
      return route.fulfill({ status: 204 });
    }
    if (path === `/api/v1/accounts/${ACCOUNT_ID}`) {
      return json(DETAIL);
    }
    if (path === `/api/v1/accounts/${ACCOUNT_ID}/history`) {
      return json(HISTORY);
    }
    if (path === `/api/v1/accounts/${ACCOUNT_ID}/stats`) {
      return json(STATS);
    }
    return json({});
  });
}

async function installFakeWebSocket(page: Page) {
  await page.addInitScript((update) => {
    class FakeWebSocket {
      static OPEN = 1;
      readyState = 1;
      onopen: (() => void) | null = null;
      onmessage: ((event: { data: string }) => void) | null = null;
      onclose: (() => void) | null = null;
      onerror: (() => void) | null = null;

      constructor(readonly url: string) {
        setTimeout(() => {
          this.onopen?.();
          this.onmessage?.({ data: JSON.stringify(update) });
        }, 10);
      }

      send() {}
      close() {
        this.readyState = 3;
      }
    }
    window.WebSocket = FakeWebSocket as unknown as typeof WebSocket;
  }, POSITION_UPDATE);
}

const COPY = {
  en: {
    server: "Server",
    login: "Account number",
    password: "Investor password",
    verify: "Verify connection",
    save: "Save account",
    viewPositions: "View positions",
    positionsTitle: "Open positions",
    history: "History",
    historyTitle: "Trade history",
    back: "Back",
    statsTitle: "Account statistics",
    statsScreenTitle: "Statistics",
    statsSummary: "Performance summary",
    winRate: "Win rate",
    disconnect: "Disconnect account",
    deleteTitle: "Disconnect this account?",
    noAccounts: "No accounts yet",
  },
  fa: {
    server: "سرور",
    login: "شماره حساب",
    password: "رمز سرمایه‌گذار",
    verify: "بررسی اتصال",
    save: "ذخیره حساب",
    viewPositions: "مشاهده پوزیشن‌ها",
    positionsTitle: "پوزیشن‌های باز",
    history: "تاریخچه",
    historyTitle: "تاریخچه معاملات",
    back: "بازگشت",
    statsTitle: "آمار حساب",
    statsScreenTitle: "آمار",
    statsSummary: "خلاصهٔ عملکرد",
    winRate: "نرخ برد",
    disconnect: "قطع حساب",
    deleteTitle: "این حساب قطع شود؟",
    noAccounts: "هنوز حسابی نیست",
  },
} as const;

for (const language of ["en", "fa"] as const) {
  for (const theme of ["dark", "light"] as const) {
    test(`${language}-${theme}-360: add -> positions -> history -> detail -> stats -> delete`, async ({
      page,
    }) => {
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
      await page.setViewportSize({ width: 360, height: 800 });
      await page.addInitScript(
        (value) => window.localStorage.setItem("smart.language", value),
        language,
      );
      await mockApi(page, theme);
      await installFakeWebSocket(page);
      const copy = COPY[language];

      await page.goto("/accounts/add");
      await page.getByLabel(copy.server).fill("AronMarkets-Demo");
      await page.getByLabel(copy.login).fill("12345678");
      await page.getByLabel(copy.password).fill("investor-secret");
      await page.getByRole("button", { name: copy.verify }).click();
      await expect(page.getByText(copy.save)).toBeVisible();
      await page.getByRole("button", { name: copy.save }).click();
      await page.getByRole("button", { name: copy.viewPositions }).click();

      await expect(
        page.getByRole("main").getByRole("heading", { name: copy.positionsTitle }),
      ).toBeVisible();
      await expect(
        page.getByText("EURUSD · " + (language === "en" ? "Buy" : "خرید")),
      ).toBeVisible();

      await page.getByRole("button", { name: copy.history }).click();
      await expect(
        page.getByRole("main").getByRole("heading", { name: copy.historyTitle }),
      ).toBeVisible();
      await expect(
        page.getByText("EURUSD · " + (language === "en" ? "Buy" : "خرید")),
      ).toBeVisible();
      await page.getByRole("main").getByRole("button", { name: copy.back }).click();

      await expect(page.getByText("••••5678")).toBeVisible();
      await page.getByRole("button", { name: copy.statsTitle }).click();
      await expect(
        page.getByRole("heading", { level: 1, name: copy.statsScreenTitle }),
      ).toBeVisible();
      await expect(page.getByRole("heading", { name: copy.statsSummary })).toBeVisible();
      await expect(page.getByText(copy.winRate)).toBeVisible();
      await page.evaluate(() => window.scrollTo(0, 0));
      await page.screenshot({
        path: `../../docs/design/p6-${language}-${theme}-360-stats.png`,
        fullPage: true,
      });
      await page.locator("header").getByRole("button", { name: copy.back }).click();

      await page.getByRole("button", { name: copy.disconnect }).click();
      const dialog = page.getByRole("dialog");
      await expect(dialog.getByText(copy.deleteTitle)).toBeVisible();
      await dialog.getByRole("button", { name: copy.disconnect }).click();
      await expect(page.getByText(copy.noAccounts)).toBeVisible();

      expect(errors).toEqual([]);
    });
  }
}
