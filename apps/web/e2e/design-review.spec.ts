import path from "node:path";

import { expect, test, type Page } from "@playwright/test";

const USER = {
  id: "user-1",
  telegram_id: 9911,
  username: "design-review",
  language: "en",
  timezone: "UTC",
  role: "user",
  plan: "free",
};

async function mockSession(page: Page, theme: "dark" | "light") {
  const user = { ...USER, theme };
  await page.route("**/api/v1/**", async (route) => {
    const url = new URL(route.request().url());
    const json = (body: unknown) =>
      route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(body) });
    if (url.pathname === "/api/v1/auth/telegram") {
      return json({ access_token: "e2e-token", token_type: "bearer", expires_in: 900, user });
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
    if (url.pathname === "/api/v1/me") return json(user);
    return json({ items: [] });
  });
}

const HEADINGS = {
  design: { en: "Design system", fa: "سیستم طراحی" },
  home: { en: "Home", fa: "خانه" },
} as const;

for (const screen of ["design", "home"] as const) {
  for (const theme of ["dark", "light"] as const) {
    for (const language of ["en", "fa"] as const) {
      test(`capture ${screen} ${theme} ${language}`, async ({ page }) => {
        await page.setViewportSize({ width: 390, height: 844 });
        await mockSession(page, theme);
        await page.goto(screen === "design" ? "/design" : "/");
        await expect(page.getByRole("heading", { name: HEADINGS[screen].en })).toBeVisible();

        if (screen === "design" && theme === "light") {
          await page.getByRole("button", { name: "Toggle theme" }).click();
        }
        if (language === "fa") {
          await page.getByRole("button", { name: "فارسی" }).click();
        }

        await expect(page.getByRole("heading", { name: HEADINGS[screen][language] })).toBeVisible();
        await expect(page.locator("html")).toHaveAttribute(
          "dir",
          language === "fa" ? "rtl" : "ltr",
        );
        await expect(page.locator("html")).toHaveAttribute("data-theme", theme);

        await page.screenshot({
          path: path.join(
            process.cwd(),
            `../../docs/design/screenshots/final-${screen}-${theme}-${language}.png`,
          ),
          fullPage: screen === "design",
        });
      });
    }
  }
}
