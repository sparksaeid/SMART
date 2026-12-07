/** Real account validation and creation API client. */

import { apiRequest } from "../../lib/api";
import type {
  AccountClient,
  AccountCredentialsPayload,
  AccountRecord,
  AccountValidation,
} from "./types";

function authHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

export const accountClient: AccountClient = {
  validate(token, payload: AccountCredentialsPayload) {
    return apiRequest<AccountValidation>("/api/v1/accounts/validate", {
      method: "POST",
      headers: authHeaders(token),
      body: JSON.stringify(payload),
    });
  },

  create(token, payload: AccountCredentialsPayload) {
    return apiRequest<AccountRecord>("/api/v1/accounts", {
      method: "POST",
      headers: authHeaders(token),
      body: JSON.stringify(payload),
    });
  },
};
