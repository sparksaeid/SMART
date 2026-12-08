import { expect, test, type Page } from "@playwright/test";

const INSTANCE_ID = "55555555-5555-4555-8555-555555555555";

const USER = {
  id: "user-1",
  telegram_id: 9201,
  username: "paper-e2e",
  language: "en",
  timezone: "UTC",
  theme: "dark",
  role: "user",
  plan: "free",
};

const DETAIL = {
  id: INSTANCE_ID,
  name: "Smart EURUSD",
  strategy_key: "smart",
  version: "1.0.0",
  params: {},
  symbols: ["EURUSD"],
  timeframe: "M15",
  status: "active",
  mode: "paper",
  paper_status: "running",
  virtual_balance: "10000.00000000",
  paper_started_at: "2026-12-07T09:00:00Z",
  created_at: "2026-12-07T08:00:00Z",
};

const EVENTS = {
  items: [
    {
      id: "event-1",
      type: "started",
      message: "Paper run started",
      payload: {},
      created_at: "2026-12-07T09:00:00Z",
    },
  ],
};

const ELIGIBILITY = {
  eligible: false,
  paper_days: 2,
  remaining_days: 5,
  missing_items: ["paper_days", "checklist"],
  checklist_version: "1",
  checklist_accepted: false,
  risk_disclosure_accepted: true,
  checklist: [
    {
      key: "loss",
      en: "Trading can lose the account.",
      fa: "معامله می‌تواند حساب را از بین ببرد.",
    },
    { key: "small", en: "Start small.", fa: "کوچک شروع کنید." },
  ],
};

const UPDATE = {
  type: "instance",
  id: INSTANCE_ID,
  mode: "paper",
  status: "active",
  paper_status: "running",
  virtual_balance: "10000.00000000",
  balance: "10010.00000000",
  equity: "10012.00000000",
  positions: [
    {
      symbol: "EURUSD",
      side: "buy",
      volume: "0.10",
      open_price: "1.10000",
      open_time: "2026-12-07T09:15:00Z",
    },
  ],
  decisions: [
    {
      id: "event-2",
      type: "position_opened",
      message: "Position opened EURUSD",
      created_at: "2026-12-07T09:15:00Z",
    },
  ],
  as_of: "2026-12-07T09:20:00Z",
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
  let accepted = false;
  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    const method = request.method();
    const json = (body: unknown) =>
      route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(body) });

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
    if (path === `/api/v1/instances/${INSTANCE_ID}`) {
      return json(DETAIL);
    }
    if (path === `/api/v1/instances/${INSTANCE_ID}/events`) {
      return json(EVENTS);
    }
    if (path === `/api/v1/instances/${INSTANCE_ID}/live-eligibility`) {
      return json(accepted ? { ...ELIGIBILITY, checklist_accepted: true } : ELIGIBILITY);
    }
    if (path === `/api/v1/instances/${INSTANCE_ID}/live-checklist` && method === "POST") {
      accepted = true;
      return json({
        ...ELIGIBILITY,
        checklist_accepted: true,
        missing_items: ["paper_days"],
      });
    }
    if (path === `/api/v1/instances/${INSTANCE_ID}/stop` && method === "POST") {
      return json({
        id: INSTANCE_ID,
        name: DETAIL.name,
        status: DETAIL.status,
        mode: "paper",
        paper_status: "stopped",
        virtual_balance: DETAIL.virtual_balance,
        paper_started_at: DETAIL.paper_started_at,
      });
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
  }, UPDATE);
}

const COPY = {
  en: {
    badge: "PAPER",
    stop: "Stop",
    stopTitle: "Stop the paper run?",
    stopAction: "Stop paper run",
    stopped: "Stopped",
    acknowledge: "I have read and accept the checklist.",
    accept: "Accept checklist",
    accepted: "Checklist accepted",
    eligibilityTitle: "Live eligibility",
  },
  fa: {
    badge: "PAPER",
    stop: "پایان",
    stopTitle: "اجرای آزمایشی پایان یابد؟",
    stopAction: "پایان اجرا",
    stopped: "متوقف",
    acknowledge: "چک‌لیست را خوانده‌ام و می‌پذیرم.",
    accept: "پذیرش چک‌لیست",
    accepted: "چک‌لیست پذیرفته شد",
    eligibilityTitle: "شرایط دسترسی به حساب واقعی",
  },
} as const;

for (const language of ["en", "fa"] as const) {
  for (const theme of ["dark", "light"] as const) {
    test(`${language}-${theme}-360: paper detail -> stop -> live checklist`, async ({ page }) => {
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

      await page.goto(`/instances/${INSTANCE_ID}`);
      await expect(page.getByText(copy.badge).first()).toBeVisible();
      await expect(page.getByText("EURUSD").first()).toBeVisible();
      await expect(page.getByText("Position opened EURUSD")).toBeVisible();
      await expect(page.getByText(copy.eligibilityTitle)).toBeVisible();

      await page.getByRole("button", { name: copy.stop, exact: true }).click();
      const dialog = page.getByRole("dialog");
      await expect(dialog.getByText(copy.stopTitle)).toBeVisible();
      await dialog.getByRole("button", { name: copy.stopAction }).click();
      await expect(page.getByText(copy.stopped).first()).toBeVisible();

      await page.getByRole("checkbox").check();
      await page.getByRole("button", { name: copy.accept }).click();
      await expect(page.getByText(copy.accepted)).toBeVisible();

      await page.evaluate(() => window.scrollTo(0, 0));
      await page.screenshot({
        path: `../../docs/design/p7-${language}-${theme}-360-paper.png`,
        fullPage: true,
      });
      expect(errors).toEqual([]);
    });
  }
}
