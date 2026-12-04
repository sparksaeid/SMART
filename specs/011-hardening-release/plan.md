# Implementation Plan: Hardening and Release 1.0.0

**Feature**: `011-hardening-release`
**Status**: Planned
**Constitution**: principles IV, V, VI, VII

## Workstreams

1. **Security review**: auth, tenants, credentials, logs, rate limits, headers, dependencies,
   admin, export/delete; fix or accept every finding with evidence.
2. **Reliability**: worker crash/retry, Redis restart, terminal loss, reconciliation, graceful
   shutdown, migration rollback.
3. **Performance**: API p95, WS latency, bundle size, FCR, backtest speed; measure on a VPS-like
   profile, not a developer laptop only.
4. **Backup/restore**: nightly `pg_dump` + candle snapshot to off-server storage; restore drill.
5. **Docs**: README, architecture, ADRs, API, strategy authoring, design system, FAQ, runbooks.
6. **UX/a11y**: WCAG AA, touch targets, keyboard, screen reader, reduced motion, fa/en copy review,
   dark/light screenshots.
7. **Release**: checklist, signed evidence, tag `v1.0.0`, no deploy without owner approval.

## Security checklist

- [ ] initData forgery/replay/expiry tests; JWT rotation/expiry.
- [ ] IDOR matrix on every endpoint; admin target ids.
- [ ] Credential ciphertext at rest; no plaintext in logs/errors; key rotation drill.
- [ ] Rate limits and lockouts; CSP/CORS/headers scan.
- [ ] Secret scan (gitleaks) on tree and history; dependency audits.
- [ ] Export/delete drill; audit completeness.
- [ ] Live flag off test: no trade path is reachable when disabled.

## Reliability drills

- Kill a worker mid-backtest -> retry/cancel leaves a correct state.
- Kill a paper runner -> resume with no duplicate trades.
- Drop Redis -> API degrades gracefully; WS reconnects; jobs resume.
- Drop an MT5 terminal -> `Disconnected`, no new trades, broker SL/TP intact.
- Restore a backup into a disposable DB -> migrations + health + sample backtest.
- Roll back one migration and redeploy the previous image.

## Performance gates

- API p95 < 300 ms (non-job), measured with k6/Locust on a VPS-like box.
- WS update < 1 s from source; 100 concurrent sockets per instance (target).
- Backtest 1y M15 < 10 s on 2 vCPU.
- Initial JS < 250 KB gzip; FCR < 1.5 s on a throttled 4G profile.
- Bundle report stored in `docs/verification/p11-performance.md`.

## Docs and runbooks

`docs/runbooks/`: deploy, rollback, key rotation, backup/restore, incident, VPS isolation.
`docs/`: architecture, ADRs, API reference (generated), strategy authoring, design system, FAQ.
All runbooks are tested commands, not prose-only; secrets are referenced by path, never printed.

## Release gate

1. All feature tasks checked with evidence; traceability complete.
2. Security/performance/reliability/accessibility checklists signed.
3. Release candidate deployed to a staging environment (owner-authorized, isolated) and soaked.
4. Changelog and version set to `1.0.0`; full qualification run.
5. Tag `v1.0.0` on the verified commit. Deployment to the shared VPS is a separate owner-approved
   action after the tag, following `docs/runbooks/vps-isolation.md`.

## Testing

- Full CI: lint, types, unit, property, parity, integration, security, e2e, audits.
- Manual: accessibility, RTL, Telegram webview, offline, reduced motion, restore drill.
- Evidence: every checklist item links to a command output, screenshot or runbook record.

## Risks

- Release pressure to skip a gate: the gate is the deliverable; defer instead of faking.
- VPS contention with `signal-trader`: measure and cap; do not deploy before the tag.
- Legal/domain unknowns: release can be tagged while production rollout waits for owner decisions.
- Flaky e2e: stabilize fixtures; never mark a flaky test as passed without a rerun record.
