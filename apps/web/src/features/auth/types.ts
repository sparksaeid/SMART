/** Auth, consent and session contracts shared by the API client and UI. */

import type { Language } from "../../lib/i18n";
import type { Theme } from "../../lib/theme";

export interface AuthUser {
  id: string;
  telegram_id: number;
  username: string | null;
  language: Language;
  timezone: string;
  theme: Theme;
  role: string;
  plan: string;
}

export interface Consent {
  kind: "risk_disclosure";
  version: string;
  language: Language;
  text: string;
  text_hash: string;
  accepted: boolean;
  accepted_at: string | null;
}

export interface AuthSession {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
  user: AuthUser;
}

export interface ConsentAcceptPayload {
  kind: "risk_disclosure";
  version: string;
  language: Language;
  text_hash: string;
}

export type AuthStatus = "loading" | "unauthenticated" | "needs_consent" | "ready" | "error";

export interface AuthClient {
  authenticate(initData: string): Promise<AuthSession>;
  getConsent(token: string, language: Language): Promise<Consent>;
  acceptConsent(token: string, payload: ConsentAcceptPayload): Promise<Consent>;
}
