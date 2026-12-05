/** Auth context consumed by the consent gate and feature screens. */

import { createContext, useContext } from "react";

import type { Language } from "../../lib/i18n";
import type { AuthStatus, AuthUser, Consent } from "./types";

export interface AuthContextValue {
  status: AuthStatus;
  user: AuthUser | null;
  token: string | null;
  consents: Partial<Record<Language, Consent>>;
  error: string | null;
  accepting: boolean;
  acceptError: string | null;
  accept: (language: Language) => Promise<void>;
  retry: () => void;
  updateUser: (patch: Partial<AuthUser>) => void;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return value;
}
