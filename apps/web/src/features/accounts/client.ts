/** Real account validation and creation API client. */

import { apiRequest } from "../../lib/api";
import type {
  AccountClient,
  AccountCredentialsPayload,
  AccountDetail,
  AccountListResponse,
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

  list(token) {
    return apiRequest<AccountListResponse>("/api/v1/accounts", {
      headers: authHeaders(token),
    });
  },

  get(token, accountId) {
    return apiRequest<AccountDetail>(`/api/v1/accounts/${accountId}`, {
      headers: authHeaders(token),
    });
  },

  delete(token, accountId) {
    return apiRequest<void>(`/api/v1/accounts/${accountId}`, {
      method: "DELETE",
      headers: authHeaders(token),
    });
  },
};
