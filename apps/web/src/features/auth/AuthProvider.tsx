/** Owns the Telegram session, consent status and auth retry state. */

import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";

import { ApiError } from "../../lib/api";
import type { Language } from "../../lib/i18n";
import { getTelegramWebApp } from "../../lib/telegram";
import { applyTheme } from "../../lib/theme";
import { AuthContext, type AuthContextValue } from "./AuthContext";
import { authClient as defaultClient } from "./client";
import type { AuthClient, AuthStatus, AuthUser, Consent } from "./types";

interface InternalState {
  status: AuthStatus;
  user: AuthUser | null;
  token: string | null;
  consents: Partial<Record<Language, Consent>>;
  error: string | null;
  accepting: boolean;
  acceptError: string | null;
}

const INITIAL: InternalState = {
  status: "loading",
  user: null,
  token: null,
  consents: {},
  error: null,
  accepting: false,
  acceptError: null,
};

function readInitData(): string {
  const fromTelegram = getTelegramWebApp()?.initData ?? "";
  if (fromTelegram) {
    return fromTelegram;
  }
  return import.meta.env.DEV ? (import.meta.env.VITE_DEV_INIT_DATA ?? "") : "";
}

function errorCode(error: unknown): string {
  return error instanceof Error ? error.message : "unknown_error";
}

export interface AuthProviderProps {
  children: ReactNode;
  client?: AuthClient;
  initData?: string;
}

export function AuthProvider({ children, client = defaultClient, initData }: AuthProviderProps) {
  const [state, setState] = useState<InternalState>(INITIAL);
  const [attempt, setAttempt] = useState(0);
  const initDataRef = useRef("");

  useEffect(() => {
    let cancelled = false;
    setState(INITIAL);

    const run = async () => {
      const resolved = initData ?? readInitData();
      initDataRef.current = resolved;
      if (!resolved) {
        if (!cancelled) {
          setState({ ...INITIAL, status: "unauthenticated" });
        }
        return;
      }

      try {
        const session = await client.authenticate(resolved);
        applyTheme(session.user.theme);
        const [en, fa] = await Promise.all([
          client.getConsent(session.access_token, "en"),
          client.getConsent(session.access_token, "fa"),
        ]);
        if (cancelled) {
          return;
        }
        setState({
          status: en.accepted || fa.accepted ? "ready" : "needs_consent",
          user: session.user,
          token: session.access_token,
          consents: { en, fa },
          error: null,
          accepting: false,
          acceptError: null,
        });
      } catch (error) {
        if (!cancelled) {
          setState({ ...INITIAL, status: "error", error: errorCode(error) });
        }
      }
    };

    void run();
    return () => {
      cancelled = true;
    };
  }, [attempt, client, initData]);

  const accept = useCallback(
    async (language: Language) => {
      const disclosure = state.consents[language];
      if (state.status !== "needs_consent" || !state.token || !disclosure) {
        setState((current) => ({ ...current, acceptError: "missing_disclosure" }));
        return;
      }

      const payload = {
        kind: disclosure.kind,
        version: disclosure.version,
        language: disclosure.language,
        text_hash: disclosure.text_hash,
      } as const;

      setState((current) => ({ ...current, accepting: true, acceptError: null }));
      try {
        let token = state.token;
        let accepted: Consent;
        try {
          accepted = await client.acceptConsent(token, payload);
        } catch (error) {
          if (!(error instanceof ApiError) || error.status !== 401) {
            throw error;
          }
          const session = await client.authenticate(initDataRef.current);
          token = session.access_token;
          accepted = await client.acceptConsent(token, payload);
        }
        setState((current) => ({
          ...current,
          status: "ready",
          token,
          accepting: false,
          acceptError: null,
          consents: { ...current.consents, [language]: accepted },
        }));
      } catch (error) {
        setState((current) => ({
          ...current,
          accepting: false,
          acceptError: errorCode(error),
        }));
      }
    },
    [client, state.consents, state.status, state.token],
  );

  const retry = useCallback(() => setAttempt((value) => value + 1), []);

  const updateUser = useCallback((patch: Partial<AuthUser>) => {
    setState((current) =>
      current.user === null ? current : { ...current, user: { ...current.user, ...patch } },
    );
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      status: state.status,
      user: state.user,
      token: state.token,
      consents: state.consents,
      error: state.error,
      accepting: state.accepting,
      acceptError: state.acceptError,
      accept,
      retry,
      updateUser,
    }),
    [accept, retry, state, updateUser],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
