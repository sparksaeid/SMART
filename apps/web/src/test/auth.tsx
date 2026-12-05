/** Ready auth context for shell/i18n component tests that skip the gate. */

import type { ReactNode } from "react";

import { AuthContext, type AuthContextValue } from "../features/auth/AuthContext";
import type { AuthUser } from "../features/auth/types";

const user: AuthUser = {
  id: "00000000-0000-0000-0000-000000000001",
  telegram_id: 1,
  username: "test",
  language: "en",
  timezone: "UTC",
  theme: "auto",
  role: "user",
  plan: "free",
};

const readyAuth: AuthContextValue = {
  status: "ready",
  user,
  token: "test-token",
  consents: {},
  error: null,
  accepting: false,
  acceptError: null,
  accept: async () => {},
  retry: () => {},
  updateUser: () => {},
};

export function ReadyAuth({ children }: { children: ReactNode }) {
  return <AuthContext.Provider value={readyAuth}>{children}</AuthContext.Provider>;
}
