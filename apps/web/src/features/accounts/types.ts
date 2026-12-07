/** Account wizard API contracts. */

export interface AccountCredentialsPayload {
  broker: "aron";
  server: string;
  login: number;
  password: string;
}

export interface AccountValidation {
  broker: string;
  server: string;
  login_masked: string;
  currency: string;
  balance: string;
  equity: string;
  margin_used: string;
  free_margin: string;
  leverage: number;
  trade_allowed: boolean;
}

export interface AccountRecord {
  id: string;
  broker: string;
  server: string;
  login_masked: string;
  access_level: string;
  mode: string;
  status: string;
  created_at: string;
}

export interface AccountClient {
  validate(token: string, payload: AccountCredentialsPayload): Promise<AccountValidation>;
  create(token: string, payload: AccountCredentialsPayload): Promise<AccountRecord>;
}
