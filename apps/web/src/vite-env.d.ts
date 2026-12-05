/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Dev-only signed Telegram initData for local browser verification. */
  readonly VITE_DEV_INIT_DATA?: string;
}
