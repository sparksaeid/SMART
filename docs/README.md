# Documentation

Product truth lives in the [SRS](source/SRS-1.1.md); engineering rules live in the
[constitution](../specs/000-constitution/constitution.md). This page is the map.

## Architecture and decisions

- [Architecture](architecture.md) - system context, package boundaries, flows and deployment shape.
- [ADRs](adr/) - material decisions, including the modular monolith, security baseline, frontend,
  MT5 connectivity and news source.
- [Open questions](open-questions.md) - unresolved items with safe defaults.
- [Engine fill model](engine/fill-model.md), [metrics](engine/metrics.md),
  [performance](engine/performance.md).

## Interfaces and guides

- [API reference](api.md) and [OpenAPI schema](api/openapi.json).
- [Strategy authoring](strategy-guide.md).
- [Design system](design/README.md) and [design review](verification/design-review.md).
- [FAQ](faq.md) in English and Persian.

## Verification evidence

- [Accessibility](verification/accessibility.md), [frontend performance](verification/frontend-performance.md),
  [API/WS load](verification/performance.md), [security review](verification/security-review.md),
  [privacy flows](verification/privacy.md), [reliability drills](verification/reliability.md).
- Phase evidence: [P0](verification/p0.md), [P1](verification/p1.md), [P2](verification/p2.md),
  [P3](verification/p3.md), [P4](verification/p4.md), [P5](verification/p5.md),
  [P6](verification/p6.md), [P7](verification/p7.md), [P8](verification/p8.md),
  [P9](verification/p9.md), [P10](verification/p10.md).
- [Docs and runbook verification](verification/docs.md).
- [Q24/Q25 closure](verification/q24-q25.md) - per-instance config, paper runtime, flatten and
  MT5 historical candles.
- [Release 1.0.0 qualification](verification/release-1.0.0.md) - automated gates and the
  Q24/Q25 live-scope decision.

## Operations

- [Deploy](runbooks/deploy.md), [rollback](runbooks/rollback.md),
  [key rotation](runbooks/key-rotation.md), [backup and restore](runbooks/backup-restore.md),
  [incident response](runbooks/incident.md), [VPS isolation](runbooks/vps-isolation.md).

## Design assets

- [Design screenshots](design/README.md) - final `/design`, home and phase flow captures in
  dark/light x en/fa.
