/** Real Smart API client for authentication and versioned consent. */

import type { Language } from "../../lib/i18n";
import { apiRequest } from "../../lib/api";
import type { AuthClient, AuthSession, Consent, ConsentAcceptPayload } from "./types";

function authHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

export const authClient: AuthClient = {
  authenticate(initData) {
    return apiRequest<AuthSession>("/api/v1/auth/telegram", {
      method: "POST",
      body: JSON.stringify({ init_data: initData }),
    });
  },

  getConsent(token, language: Language) {
    return apiRequest<Consent>(`/api/v1/consent?language=${language}`, {
      headers: authHeaders(token),
    });
  },

  acceptConsent(token, payload: ConsentAcceptPayload) {
    return apiRequest<Consent>("/api/v1/consent", {
      method: "POST",
      headers: authHeaders(token),
      body: JSON.stringify(payload),
    });
  },
};
