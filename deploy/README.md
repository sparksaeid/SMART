# Deploy assets

Production Compose, Caddy and scripts live here from P11/P12. Nothing here is deployed yet.

See `docs/runbooks/deploy.md` for the release-day procedure and `deploy/staging/README.md` for the
isolated staging stack.

Hard rules:

- The VPS also runs the live `signal-trader` stack. Smart uses a separate directory, Compose
  project (`smart`), host ports from 8081, its own database volume and its own Caddy site block.
- Never edit, restart or prune the existing stack.
- No deployment before release `1.0.0` is tagged and the P12 checklist passes.

See `docs/runbooks/vps-isolation.md`.
