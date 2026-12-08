import { expect, test, type Page } from "@playwright/test";

const USER = {
  id: "admin-1",
  telegram_id: 9901,
  username: "e2e-admin",
  language: "en",
  timezone: "UTC",
  theme: "dark",
  role: "admin",
  plan: "free",
};

const TARGET = {
  id: "user-1",
  telegram_id: 9902,
  username: "support-target",
  language: "en",
  status: "active",
  role: "user",
  plan: "free",
  created_at: "2026-12-01T00:00:00Z",
};

const INSTANCE = {
  id: "instance-1",
  name: "Paper EURUSD",
  user_id: "user-1",
  telegram_id: 9902,
  username: "support-target",
  strategy_key: "smart",
  version: "1.0.0",
  mode: "paper",
  status: "active",
  paper_status: "running",
  symbols: ["EURUSD"],
  timeframe: "M15",
  risk_pause_reason: null,
  created_at: "2026-12-01T00:00:00Z",
};

const CONSENT = {
  kind: "risk_disclosure",
  version: "1.0.0",
  language: "en",
  text: "Risk disclosure",
  text_hash: "sha256:" + "a".repeat(64),
  accepted: true,
  accepted_at: "2026-12-01T00:00:00Z",
};

async function mockApi(page: Page, language: "en" | "fa", theme: "dark" | "light") {
  let suspended = false;
  let maintenance = false;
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
        user: { ...USER, language, theme },
      });
    }
    if (path === "/api/v1/consent") {
      return json({ ...CONSENT, language: url.searchParams.get("language") ?? "en" });
    }
    if (path === "/api/v1/me") {
      return json({ ...USER, language, theme });
    }
    if (path === "/api/v1/admin/health") {
      return json({
        generated_at: "2026-12-08T12:00:00Z",
        metrics: {
          active_users: 12,
          active_instances: 4,
          paper_running: 2,
          running_backtests: 1,
          queue_depth: 3,
          backtest_failure_rate: 0.25,
          terminals: { total: 2, connected: 1, error: 1 },
        },
        components: [
          { name: "database", status: "ok", detail: null, checked_at: "2026-12-08T12:00:00Z" },
          {
            name: "redis",
            status: "ok",
            detail: "queue depth 3",
            checked_at: "2026-12-08T12:00:00Z",
          },
          {
            name: "worker",
            status: "ok",
            detail: "heartbeat 3s ago",
            checked_at: "2026-12-08T12:00:00Z",
          },
          {
            name: "market_data",
            status: "degraded",
            detail: "1 of 2 feeds failed",
            checked_at: "2026-12-08T12:00:00Z",
          },
          {
            name: "terminals",
            status: "degraded",
            detail: "1 of 2 accounts in error",
            checked_at: "2026-12-08T12:00:00Z",
          },
        ],
      });
    }
    if (path === "/api/v1/admin/users") {
      return json({ items: [TARGET], total: 1, limit: 50, offset: 0 });
    }
    if (path === `/api/v1/admin/users/${TARGET.id}`) {
      return json({
        ...TARGET,
        status: suspended ? "suspended" : "active",
        timezone: "UTC",
        risk_ack_at: null,
        deleted_at: null,
        limits: {
          max_concurrent: 2,
          max_years: 5,
          daily_quota: 30,
          overflow: "reject",
          is_override: false,
        },
        instances: [INSTANCE],
        backtest_count: 1,
        recent_backtests: [],
      });
    }
    if (path === `/api/v1/admin/users/${TARGET.id}/suspend` && method === "POST") {
      suspended = true;
      return json({ user_id: TARGET.id, status: "suspended", changed: true });
    }
    if (path === "/api/v1/admin/instances") {
      return json({ items: [INSTANCE], total: 1, limit: 100, offset: 0 });
    }
    if (path === "/api/v1/admin/maintenance") {
      if (method === "PUT") {
        const body = request.postDataJSON() as { enabled: boolean };
        maintenance = body.enabled;
      }
      return json({
        enabled: maintenance,
        message_en: "Maintenance",
        message_fa: "نگهداری",
        updated_at: null,
      });
    }
    if (path === "/api/v1/admin/instances/emergency-stop" && method === "POST") {
      return json({ stopped: 1 });
    }
    if (path === "/api/v1/admin/flags") {
      return json({
        live_trading_enabled: false,
        risk_max_risk_percent: "2.00",
        risk_max_total_open_percent: "10.00",
        risk_max_daily_loss_percent: "10.00",
        backtest_max_concurrent: 2,
        backtest_max_years: 5,
        backtest_daily_quota: 30,
        updated_at: null,
        updated_by: null,
      });
    }
    if (path === "/api/v1/admin/broadcast/preview") {
      return json({
        targeted: 2,
        sample: [
          { user_id: "user-1", telegram_id: 9902, username: "support-target", language: "en" },
          { user_id: "user-2", telegram_id: 9903, username: "fa-user", language: "fa" },
        ],
        title_en: "Maintenance",
        title_fa: "نگهداری",
        body_en: "Read-only for 30 minutes.",
        body_fa: "تا ۳۰ دقیقه فقط‌خواندنی.",
      });
    }
    if (path === "/api/v1/admin/broadcast" && method === "POST") {
      return json({ targeted: 2, queued: 2, deferred: 0, suppressed: 0 });
    }
    return json({ items: [] });
  });
}

const COPY = {
  en: {
    dashboard: "Platform overview",
    users: "Users",
    suspend: "Suspend",
    suspended: "User suspended.",
    instances: "Instances",
    global: "Global emergency stop",
    globalBody: "Type STOP ALL to pause all active live instances and notify their owners.",
    globalAction: "Stop all live",
    globalDone: "1 live instances paused.",
    confirmation: "Confirmation",
    flags: "Flags and platform limits",
    flagsNav: "Flags & broadcast",
    titleEn: "English title",
    titleFa: "Persian title",
    bodyEn: "English body",
    bodyFa: "Persian body",
    preview: "Preview",
    recipients: "2 recipients",
    send: "Send broadcast",
    sent: "Targeted 2; queued 2, deferred 0.",
  },
  fa: {
    dashboard: "نمای کلی پلتفرم",
    users: "کاربران",
    suspend: "تعلیق",
    suspended: "کاربر معلق شد.",
    instances: "اجراها",
    global: "توقف اضطراری سراسری",
    globalBody: "برای تعلیق همه اجراهای زنده و اطلاع به صاحبان آن‌ها، STOP ALL را تایپ کنید.",
    globalAction: "توقف همه زنده‌ها",
    globalDone: "1 اجرای زنده معلق شد.",
    confirmation: "تأیید",
    flags: "فلگ‌ها و محدودیت پلتفرم",
    flagsNav: "فلگ‌ها و پیام همگانی",
    titleEn: "عنوان انگلیسی",
    titleFa: "عنوان فارسی",
    bodyEn: "متن انگلیسی",
    bodyFa: "متن فارسی",
    preview: "پیش‌نمایش",
    recipients: "2 گیرنده",
    send: "ارسال پیام",
    sent: "هدف 2؛ صف 2، تعویق 0.",
  },
} as const;

for (const language of ["en", "fa"] as const) {
  for (const theme of ["dark", "light"] as const) {
    test(`${language}-${theme}-desktop: admin dashboard -> suspend -> global stop -> broadcast`, async ({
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
        if (message.type() === "error" && !message.location().url.includes("telegram.org")) {
          errors.push(message.text());
        }
      });
      await page.setViewportSize({ width: 1280, height: 900 });
      await page.addInitScript(
        (value) => window.localStorage.setItem("smart.language", value),
        language,
      );
      await mockApi(page, language, theme);
      const copy = COPY[language];

      await page.goto("/admin");
      await expect(page.getByText(copy.dashboard)).toBeVisible();
      await expect(page.getByText("12", { exact: true })).toBeVisible();
      await expect(page.getByText("1 of 2 feeds failed")).toBeVisible();

      await page.getByRole("link", { name: copy.users }).click();
      await expect(page.getByText("support-target")).toBeVisible();
      await page
        .getByRole("button", { name: /support-target|9902/ })
        .first()
        .click();
      await expect(page.getByRole("button", { name: copy.suspend })).toBeVisible();
      await page.getByRole("button", { name: copy.suspend }).click();
      await expect(page.getByText(copy.suspended)).toBeVisible();

      await page.getByRole("link", { name: copy.instances }).click();
      await page.getByRole("button", { name: copy.global }).click();
      await expect(page.getByText(copy.globalBody)).toBeVisible();
      await page.getByLabel(copy.confirmation).fill("STOP ALL");
      await page.getByRole("button", { name: copy.globalAction }).click();
      await expect(page.getByText(copy.globalDone)).toBeVisible();

      await page.getByRole("link", { name: copy.flagsNav }).click();
      await page.getByLabel(copy.titleEn).fill("Maintenance");
      await page.getByLabel(copy.titleFa).fill("نگهداری");
      await page.getByLabel(copy.bodyEn).fill("Read-only for 30 minutes.");
      await page.getByLabel(copy.bodyFa).fill("تا ۳۰ دقیقه فقط‌خواندنی.");
      await page.getByRole("button", { name: copy.preview }).click();
      await expect(page.getByText(copy.recipients)).toBeVisible();
      await page.getByRole("button", { name: copy.send }).click();
      await expect(page.getByText(copy.sent)).toBeVisible();

      await page.evaluate(() => window.scrollTo(0, 0));
      await page.screenshot({
        path: `../../docs/design/p10-${language}-${theme}-admin.png`,
        fullPage: true,
      });
      expect(errors).toEqual([]);
    });
  }
}
