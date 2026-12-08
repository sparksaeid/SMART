import path from "node:path";

import { expect, test, type Page } from "@playwright/test";

const AXE = path.join(process.cwd(), "node_modules/axe-core/axe.min.js");

type Violation = {
  id: string;
  impact: string | null;
  help: string;
  nodes: { target: string[]; html: string }[];
};

async function axeViolations(page: Page): Promise<Violation[]> {
  await page.addScriptTag({ path: AXE });
  const result = await page.evaluate(async () => {
    const axe = (
      window as unknown as {
        axe: { run: (root: Document, options: object) => Promise<unknown> };
      }
    ).axe;
    return (await axe.run(document, {
      runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa", "best-practice"] },
    })) as { violations: Violation[] };
  });
  return result.violations.filter(
    (violation) => violation.impact === "critical" || violation.impact === "serious",
  );
}

async function expectAccessible(page: Page) {
  const violations = await axeViolations(page);
  expect(
    violations.map((violation) => ({
      id: violation.id,
      help: violation.help,
      nodes: violation.nodes.slice(0, 3).map((node) => node.html),
    })),
  ).toEqual([]);
}

const BASE_USER = {
  id: "user-1",
  telegram_id: 9911,
  username: "axe-user",
  language: "en",
  timezone: "UTC",
  role: "user",
  plan: "free",
};

async function mockSession(page: Page, theme: "dark" | "light", role: "user" | "admin") {
  const user = { ...BASE_USER, theme, role };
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
    if (url.pathname === "/api/v1/admin/health") {
      return json({
        generated_at: "2026-12-08T12:00:00Z",
        metrics: {
          active_users: 1,
          active_instances: 1,
          paper_running: 0,
          running_backtests: 0,
          queue_depth: 0,
          backtest_failure_rate: 0,
          terminals: { total: 0, connected: 0, error: 0 },
        },
        components: [
          { name: "database", status: "ok", detail: null, checked_at: "2026-12-08T12:00:00Z" },
        ],
      });
    }
    return json({ items: [] });
  });
}

for (const theme of ["dark", "light"] as const) {
  test(`design system passes WCAG AA in ${theme}`, async ({ page }) => {
    await page.goto("/design");
    await expect(page.getByRole("heading", { level: 1, name: "Design system" })).toBeVisible();
    if (theme === "light") {
      await page.getByRole("button", { name: "Toggle theme" }).click();
      await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
    }
    await expectAccessible(page);
  });

  test(`home passes WCAG AA in ${theme}`, async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await mockSession(page, theme, "user");
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Home" })).toBeVisible();
    await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
    await expectAccessible(page);
  });

  test(`admin dashboard passes WCAG AA in ${theme}`, async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 });
    await mockSession(page, theme, "admin");
    await page.goto("/admin");
    await expect(page.getByText("Platform overview")).toBeVisible();
    await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
    await expectAccessible(page);
  });
}

test("more menu passes WCAG AA", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await mockSession(page, "dark", "admin");
  await page.goto("/more");
  await expect(page.getByRole("heading", { name: "More" })).toBeVisible();
  await expectAccessible(page);
});

test("interactive controls meet the 44px touch target", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await mockSession(page, "dark", "user");

  for (const [path, heading] of [
    ["/", "Home"],
    ["/design", "Design system"],
  ] as const) {
    await page.goto(path);
    await expect(page.getByRole("heading", { name: heading })).toBeVisible();

    const undersized = await page.evaluate(() => {
      const targets = Array.from(
        document.querySelectorAll<HTMLElement>(
          'button, [role="switch"], [role="tab"], nav a[href]',
        ),
      );
      return targets
        .filter((element) => {
          const style = getComputedStyle(element);
          const rect = element.getBoundingClientRect();
          return (
            style.visibility !== "hidden" &&
            style.display !== "none" &&
            rect.width > 0 &&
            rect.height > 0 &&
            (rect.width < 43.5 || rect.height < 43.5)
          );
        })
        .map((element) => {
          const rect = element.getBoundingClientRect();
          return `${element.tagName.toLowerCase()} "${element.textContent?.trim().slice(0, 30)}" ${Math.round(rect.width)}x${Math.round(rect.height)}`;
        });
    });
    expect(undersized, path).toEqual([]);
  }
});

test("primary navigation works from the keyboard with a visible focus ring", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await mockSession(page, "dark", "user");
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Home" })).toBeVisible();

  let focused = false;
  for (let index = 0; index < 30; index += 1) {
    await page.keyboard.press("Tab");
    const state = await page.evaluate(() => {
      const active = document.activeElement as HTMLElement | null;
      if (!active) return null;
      const style = getComputedStyle(active);
      return {
        href: active.getAttribute("href"),
        outlineStyle: style.outlineStyle,
        outlineWidth: style.outlineWidth,
      };
    });
    if (state?.href === "/positions") {
      expect(state.outlineStyle).toBe("solid");
      expect(Number.parseFloat(state.outlineWidth)).toBeGreaterThanOrEqual(2);
      focused = true;
      break;
    }
  }
  expect(focused, "the Positions tab is reachable with Tab").toBe(true);

  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "Positions" })).toBeVisible();
});

test("Persian renders RTL without horizontal overflow", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await mockSession(page, "dark", "user");
  await page.goto("/");
  await page.getByRole("button", { name: "فارسی" }).click();
  await expect(page.getByRole("heading", { name: "خانه" })).toBeVisible();
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");

  const layout = await page.evaluate(() => {
    const links = Array.from(document.querySelectorAll("nav a[href]"));
    const first = links[0]?.getBoundingClientRect();
    const last = links[links.length - 1]?.getBoundingClientRect();
    return {
      firstX: first?.x ?? 0,
      lastX: last?.x ?? 0,
      overflow: document.documentElement.scrollWidth - window.innerWidth,
    };
  });
  expect(layout.firstX).toBeGreaterThan(layout.lastX);
  expect(layout.overflow).toBeLessThanOrEqual(1);
  await expectAccessible(page);
});

test.describe("reduced motion", () => {
  test.use({ reducedMotion: "reduce" });

  test("disables transitions and animations", async ({ page }) => {
    await page.goto("/design");
    await expect(page.getByRole("heading", { level: 1, name: "Design system" })).toBeVisible();
    const duration = await page
      .getByRole("button", { name: "Primary" })
      .evaluate((element) => Number.parseFloat(getComputedStyle(element).transitionDuration));
    expect(duration).toBeLessThan(0.01);
  });
});
