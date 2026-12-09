# Staging

The staging stack runs as Compose project `smart-staging` in `/home/smart/staging`, isolated from
the live `signal-trader` stack. It uses host ports 8081 (API) and 8082 (web), its own Postgres
volume and no shared containers.

1. Clone the candidate into `/home/smart/staging/app`.
2. Copy `deploy/staging.env.example` to `/home/smart/staging/staging.env`, fill the secrets and
   `chmod 600` it. Do not commit it.
3. Run `deploy/staging/deploy.sh`.
4. Smoke `http://127.0.0.1:8081/healthz`, `/readyz`, `http://127.0.0.1:8082/` and the admin flows
   over an SSH tunnel.
5. The bot profile is optional: `docker compose ... --profile bot up -d`.
6. Enable `smart-soak-snapshot.timer` to append health/paper samples to `/home/smart/staging/soak.log`
   every 15 minutes during a soak.

The MT5 data terminal is required for paper and admin re-sync. Set `MT5_DATA_LOGIN`,
`MT5_DATA_PASSWORD`, `MT5_DATA_SERVER`, `MT5_DATA_TERMINAL_PATH`, `MT5_BRIDGE_HOST=10.200.0.2`,
`MT5_BRIDGE_PORT=22347`, `MT5_SERVER_UTC_OFFSET_HOURS` and `MT5_DATA_TIMEOUT_MS` on the host;
never commit them. Install the isolated terminal described in `deploy/staging/mt5/README.md`.
