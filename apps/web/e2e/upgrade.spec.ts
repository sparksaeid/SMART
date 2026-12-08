import { expect, test, type Page } from "@playwright/test";

const INSTANCE_ID = "77777777-7777-4777-8777-777777777777";

const USER = {
  id: "user-1",
  telegram_id: 9301,
  username: "upgrade-e2e",
  language: "en",
  timezone: "UTC",
  theme: "dark",
  role: "user",
  plan: "free",
};

const UPDATE = {
  available: true,
  breaking: false,
  current_version: "1.0.0",
  latest_version: "1.1.0",
  latest_version_id: "version-2",
  changelog_en: "Faster EMA and a new threshold.",
  changelog_fa: "EMA سریع‌تر و آستانه جدید.",
  changes: [
    { key: "threshold", kind: "added", old_key: null, old: null, new: 0.5 },
    { key: "fast", kind: "changed", old_key: "old_fast", old: 10, new: 12 },
  ],
  reason: "compatible",
};

const UPDATED = {
  ...UPDATE,
  available: false,
  current_version: "1.1.0",
  latest_version: null,
  latest_version_id: null,
  changes: [],
  reason: "up to date",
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
  let upgraded = false;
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
    if (path === `/api/v1/instances/${INSTANCE_ID}/update`) {
      return json(upgraded ? UPDATED : UPDATE);
    }
    if (path === `/api/v1/instances/${INSTANCE_ID}/version-history`) {
      return json({
        items: upgraded
          ? [
              {
                action: "upgrade",
                from_version: "1.0.0",
                to_version: "1.1.0",
                from_params: {},
                to_params: {},
                created_at: "2026-12-08T12:00:00Z",
              },
            ]
          : [],
      });
    }
    if (path === `/api/v1/instances/${INSTANCE_ID}/upgrade` && method === "POST") {
      upgraded = true;
      return json({});
    }
    return json({});
  });
}

const COPY = {
  en: {
    title: "Update available",
    changelog: "Faster EMA and a new threshold.",
    upgrade: "Upgrade to v1.1.0",
    confirm: "Upgrade this instance?",
    action: "Upgrade now",
    done: "1.1.0 is up to date",
  },
  fa: {
    title: "به‌روزرسانی موجود",
    changelog: "EMA سریع‌تر و آستانه جدید.",
    upgrade: "ارتقا به v1.1.0",
    confirm: "این اجرا ارتقا یابد؟",
    action: "همین حالا ارتقا بده",
    done: "1.1.0 به‌روز است",
  },
} as const;

for (const language of ["en", "fa"] as const) {
  for (const theme of ["dark", "light"] as const) {
    test(`${language}-${theme}-360: update card -> diff -> upgrade`, async ({ page }) => {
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
      const copy = COPY[language];

      await page.goto(`/instances/${INSTANCE_ID}/version`);
      await expect(page.getByText(copy.title)).toBeVisible();
      await expect(page.getByText(copy.changelog)).toBeVisible();
      await expect(page.getByText("threshold", { exact: true })).toBeVisible();

      await page.getByRole("button", { name: copy.upgrade }).click();
      const dialog = page.getByRole("dialog");
      await expect(dialog.getByText(copy.confirm)).toBeVisible();
      await dialog.getByRole("button", { name: copy.action }).click();
      await expect(page.getByText(copy.done)).toBeVisible();

      await page.evaluate(() => window.scrollTo(0, 0));
      await page.screenshot({
        path: `../../docs/design/p9-${language}-${theme}-360-upgrade.png`,
        fullPage: true,
      });
      expect(errors).toEqual([]);
    });
  }
}
