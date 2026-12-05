/** First-launch auth, language, intro and consent flow tests. */

import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../lib/api";
import i18n from "../../lib/i18n";
import { AuthProvider } from "./AuthProvider";
import { ConsentGate } from "./ConsentGate";
import type { AuthClient, AuthSession, Consent } from "./types";

const SESSION: AuthSession = {
  access_token: "token",
  token_type: "bearer",
  expires_in: 900,
  user: {
    id: "00000000-0000-0000-0000-000000000001",
    telegram_id: 1,
    username: "test",
    language: "en",
    timezone: "UTC",
    theme: "auto",
    role: "user",
    plan: "free",
  },
};

function disclosure(language: "en" | "fa", accepted = false): Consent {
  return {
    kind: "risk_disclosure",
    version: "1.0.0",
    language,
    text:
      language === "fa"
        ? "# افشای ریسک\n\nمتن آزمایشی افشای ریسک برای تست."
        : "# Risk Disclosure\n\nTest risk disclosure text.",
    text_hash: `hash-${language}`,
    accepted,
    accepted_at: accepted ? "2026-12-05T00:00:00Z" : null,
  };
}

function makeClient(overrides: Partial<AuthClient> = {}) {
  return {
    authenticate: vi.fn<AuthClient["authenticate"]>(async () => SESSION),
    getConsent: vi.fn<AuthClient["getConsent"]>(async (_token, language) => disclosure(language)),
    acceptConsent: vi.fn<AuthClient["acceptConsent"]>(async (_token, payload) =>
      disclosure(payload.language, true),
    ),
    ...overrides,
  };
}

async function goToDisclosure() {
  await screen.findByRole("heading", { name: "Choose your language" });
  await userEvent.click(screen.getByRole("button", { name: "Continue" }));
  await screen.findByRole("heading", { name: "How Smart works" });
  await userEvent.click(screen.getByRole("button", { name: "Continue" }));
  await screen.findByRole("heading", { name: "Risk disclosure" });
}

function renderFlow(client: AuthClient, initData = "signed") {
  return render(
    <AuthProvider client={client} initData={initData}>
      <ConsentGate>
        <p>app home</p>
      </ConsentGate>
    </AuthProvider>,
  );
}

describe("first launch consent", () => {
  beforeEach(async () => {
    window.localStorage.clear();
    document.documentElement.dir = "ltr";
    await i18n.changeLanguage("en");
  });

  it("asks the user to open the app inside Telegram when initData is missing", async () => {
    const client = makeClient();
    renderFlow(client, "");

    expect(await screen.findByText("Open Smart in Telegram")).toBeInTheDocument();
    expect(client.authenticate).not.toHaveBeenCalled();
  });

  it("skips the gate when the current consent version is accepted", async () => {
    const client = makeClient({
      getConsent: vi.fn<AuthClient["getConsent"]>(async (_token, language) =>
        disclosure(language, true),
      ),
    });
    renderFlow(client);

    expect(await screen.findByText("app home")).toBeInTheDocument();
    expect(client.getConsent).toHaveBeenCalledTimes(2);
    expect(client.getConsent).toHaveBeenCalledWith("token", "en");
    expect(client.getConsent).toHaveBeenCalledWith("token", "fa");
  });

  it("walks language, intro and disclosure, then accepts in Persian", async () => {
    const client = makeClient();
    renderFlow(client);

    expect(
      await screen.findByRole("heading", { name: "Choose your language" }),
    ).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /فارسی/ }));

    expect(
      await screen.findByRole("heading", { name: "زبان خود را انتخاب کنید" }),
    ).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "ادامه" }));

    expect(
      await screen.findByRole("heading", { name: "Smart چطور کار می‌کند" }),
    ).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "ادامه" }));

    expect(await screen.findByRole("heading", { name: "افشای ریسک" })).toBeInTheDocument();
    const accept = screen.getByRole("button", { name: "می‌پذیرم و ادامه می‌دهم" });
    expect(accept).toBeDisabled();

    await userEvent.click(screen.getByRole("checkbox"));
    expect(accept).toBeEnabled();
    await userEvent.click(accept);

    expect(await screen.findByText("app home")).toBeInTheDocument();
    expect(client.acceptConsent).toHaveBeenCalledWith("token", {
      kind: "risk_disclosure",
      version: "1.0.0",
      language: "fa",
      text_hash: "hash-fa",
    });
  });

  it("keeps the user on the disclosure when saving consent fails", async () => {
    const client = makeClient({
      acceptConsent: vi.fn<AuthClient["acceptConsent"]>(async () => {
        throw new Error("network_error");
      }),
    });
    renderFlow(client);
    await goToDisclosure();

    await userEvent.click(screen.getByRole("checkbox"));
    await userEvent.click(screen.getByRole("button", { name: "Accept and continue" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Could not save your consent");
    expect(screen.queryByText("app home")).not.toBeInTheDocument();
  });

  it("refreshes an expired token once and saves the consent", async () => {
    let attempts = 0;
    const client = makeClient({
      acceptConsent: vi.fn<AuthClient["acceptConsent"]>(async (_token, payload) => {
        attempts += 1;
        if (attempts === 1) {
          throw new ApiError(401, "unauthorized", "expired token");
        }
        return disclosure(payload.language, true);
      }),
    });
    renderFlow(client);
    await goToDisclosure();

    await userEvent.click(screen.getByRole("checkbox"));
    await userEvent.click(screen.getByRole("button", { name: "Accept and continue" }));

    expect(await screen.findByText("app home")).toBeInTheDocument();
    expect(client.authenticate).toHaveBeenCalledTimes(2);
    expect(client.acceptConsent).toHaveBeenCalledTimes(2);
  });

  it("shows a designed error state when authentication fails", async () => {
    const client = makeClient({
      authenticate: vi.fn<AuthClient["authenticate"]>(async () => {
        throw new Error("network_error");
      }),
    });
    renderFlow(client);

    expect(await screen.findByRole("alert")).toHaveTextContent("Could not sign you in");
    expect(screen.queryByText("app home")).not.toBeInTheDocument();
  });
});
