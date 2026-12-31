# Architecture Decision Records (ADRs)

This directory contains the Architecture Decision Records (ADRs) for the project. ADRs capture significant technical decisions, the context in which they were made, and the rationale behind them.

## Index

| ADR | Title | Status | Date |
| :--- | :--- | :--- | :--- |
| [0001](0001-postgresql-primary-database.md) | Use PostgreSQL as Primary Database | Accepted | 2025-07-31 |
| [0002](0002-redis-caching-strategy.md) | Caching Strategy (Redis) | Accepted | 2025-07-31 |
| [0003](0003-local-memory-management.md) | Local Memory Management (LanceDB) | Accepted | 2025-07-31 |
| [0004](0004-adopt-regulated-adr-framework.md) | Adopt Regulated Architecture Decision Record (RADR) Framework | Accepted | 2026-08-08 |
| [0005](0005-local-memory-rag-architecture.md) | Local Memory RAG Architecture | Accepted | 2026-08-15 |
| [0006](0006-repository-security-posture-hardening.md) | Repository Security Posture Assessment and Script Hardening | Accepted | 2026-09-03 |
| [0007](0007-reorganize-repository-structure.md) | Reorganize Repository Structure | Accepted | 2026-09-15 |
| [0008](0008-hyphenated-naming-convention.md) | Hyphenated Naming Convention | Accepted | 2026-09-15 |
| [0009](0009-production-vs-development-separation.md) | Production vs. Development Separation | Accepted | 2026-09-15 |
| [0010](0010-management-script-centralization.md) | Management Script Centralization | Accepted | 2026-09-15 |
| [0011](0011-categorical-skill-organization.md) | Categorical Skill Organization | Accepted | 2026-09-15 |
| [0012](0012-project-completion-and-handover.md) | Project Completion and Handover | Accepted | 2026-09-15 |
| [0013](0013-deploy-skills-root-resolution-and-traversal-hardening.md) | Deploy Skills Root Path Resolution and Directory Traversal Hardening | Accepted | 2026-09-07 |
| [0014](0014-independent-repository-for-skills-backup.md) | Independent Repository for Skills Backup | Accepted | 2026-09-07 |
| [0015](0015-powershell-pro-skill-and-harness-interop.md) | Addition of powershell-pro Shell Skill and Harness Interop | Accepted | 2026-10-11 |
| [0016](0016-fork-guardrail-and-preflight-memory-protocol.md) | Fork Guardrail and Pre-Flight Memory Retrieval Protocol | Accepted | 2026-10-12 |
| [0017](0017-trusted-oss-ci-pip-mtls-client-cert-and-secret-fallback.md) | Export `PIP_CLIENT_CERT` mTLS Bundle and Secret Fallback Guard in `trusted-oss-github-setup` CI Template | Accepted | 2026-12-04 |
| [0018](0018-ppt-designer-multi-plane-presentation-architecture.md) | `ppt-designer` Multi-Plane Presentation Engine, Subject-Aware Theming, and Inline Hyperlinked Footnotes | Accepted | 2026-12-13 |
| [0019](0019-ppt-designer-v4-editorial-craft-multi-theme-and-scotia-typography.md) | `ppt-designer` v4.1 Visual Craft — Gamma Editorial, SlidesPilot Pastel Studio, Kimi Morandi, Multi-Theme Mixing & Scotia Typography | Accepted | 2026-12-13 |
| [0020](0020-bitwarden-cli-zero-exposure-secret-injection.md) | `bitwarden-cli` Zero-Exposure Agent Secret Injection Architecture | Accepted | 2026-12-19 |
| [0021](0021-pi-llama-cpp-dynamic-catalog-refresh.md) | `pi-llama-cpp-catalog` Dynamic Pi Harness Model Catalog Refresh for Single-Model & Router-Mode llama.cpp | Accepted | 2026-12-28 |
| [0022](0022-agent-secrets-management-runtime-injection-skill.md) | `agent-secrets-management` Zero-Exposure Runtime Secrets Skill | Accepted | 2026-12-30 |
| [0023](0023-narrated-slide-video-pipeline-and-skill-sync.md) | `narrated-slide-video` Pipeline and Cross-Client Skill Synchronization | Accepted | 2026-12-31 |

## Lifecycle
- **Proposed**: The decision is being discussed.
- **Accepted**: The decision is finalized and implemented.
- **Superseded**: The decision has been replaced by a newer ADR.

## Governance Strategy
For principles and operating procedures governing the identification, documentation, and lifecycle management of architectural decisions, see the [ADR Governance Strategy](ADR_Governance_Strategy.md).

## Review Checklist
- [x] Related ADRs linked
- [x] ADR index updated
- [x] Rationale is clearly explained
- [x] Consequences (pros/cons) are documented

