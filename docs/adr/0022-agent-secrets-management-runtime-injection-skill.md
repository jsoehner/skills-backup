# ADR-0022: `agent-secrets-management` Zero-Exposure Runtime Secrets Skill

- **Status:** Accepted
- **Date:** 2026-12-30
- **Deciders:** Jeff Soehner
- **Related:** [ADR-0006](0006-repository-security-posture-hardening.md), [ADR-0016](0016-fork-guardrail-and-preflight-memory-protocol.md), [ADR-0020](0020-bitwarden-cli-zero-exposure-secret-injection.md), `okf:bitwarden_cli_agent_zero_exposure_session_pattern`

## Context
Two existing skills covered adjacent parts of secrets handling:
- `bitwarden-cli` ([ADR-0020](0020-bitwarden-cli-zero-exposure-secret-injection.md)) focuses exclusively on Bitwarden (`bw`/`bws`) session unlock and subshell injection.
- `config-skills/secrets-management` focuses on CI/CD pipeline secret stores (GitHub Actions, GitLab CI, Terraform, External Secrets Operator).

In real multi-agent troubleshooting (such as resolving conflicting NAS SMB credentials across `~/.credentials`, `.env`, and multiple Bitwarden items during `media-manager` backups), agents stalled because they lacked a single, unified runtime playbook covering:
1. All four runtime secret layers (process env / `.env`, dotfiles, RAM-backed password-manager session files, and Vault/cloud secret manager APIs).
2. Safe metadata-only inspection (key names, file modes, byte sizes — never values).
3. Zero-echo, read-only disambiguation probes when multiple credential candidates or domains/workgroups exist.
4. Consistent teardown of RAM-backed session files and leased Vault tokens.

## Decision
Add a new top-level, self-contained skill **`agent-secrets-management`** ([agent-secrets-management/SKILL.md](../../agent-secrets-management/SKILL.md)) complementary to `bitwarden-cli` and `config-skills/secrets-management`.

Key architectural elements:
1. **Four-Layer Tiered Discovery:** Process env & `.env*` → restricted dotfiles (`~/.credentials`, `~/.netrc`, `~/.pgpass`, `~/.aws/credentials`) → password-manager session files & CLIs (`bw`/`bws`, `op`, `rbw`, `pass`, Keychain) → Vault & cloud secret manager APIs (HashiCorp Vault CLI/HTTPS API, AWS Secrets Manager, GCP Secret Manager, Azure Key Vault).
2. **Strict Zero-Exposure Guardrails:** Never paste secrets in chat, never echo/dump values, never pass secrets on CLI argv (`--password`, `-p`), enforce `chmod 600` on RAM-backed `tmpfs` files (`/run/user/$(id -u)/`), and enforce TLS verification on vault API calls.
3. **Anti-Stalling Disambiguation Pattern:** Include a safe, read-only, zero-echo probing pattern (with lockout-safety guidance) that outputs only `[OK]`/`[FAIL]`, item ID, username, password length, and scope/error status, unlinking ephemeral `tmpfs` auth files unconditionally in `finally`/`trap`.
4. **Explicit Teardown:** Lock password managers, revoke leased Vault tokens, and remove runtime session/probe files upon completion.

## Architecture Flow

```mermaid
flowchart LR
    L1["Layer 1: Env & .env"] --> L2["Layer 2: Dotfiles (600)"]
    L2 --> L3["Layer 3: PM Session Files (tmpfs)"]
    L3 --> L4["Layer 4: Vault / Cloud APIs"]
    L4 --> P["Zero-Echo Read-Only Probe"]
    P --> I["Subshell Injection (no argv/echo)"]
    I --> T["Lock / Revoke & Unlink tmpfs"]
```

## Consequences
### Positive
- Prevents agents from stalling when credentials live across mixed sources (`.env`, `~/.credentials`, Bitwarden, Vault APIs) or have duplicate/conflicting entries.
- Preserves strict separation of concerns: `bitwarden-cli` remains a concise Bitwarden quickref, `secrets-management` covers CI/CD pipelines, and `agent-secrets-management` governs agent runtime injection.
- Works consistently across `pi`, `gemini`, `claude`, `opencode`, and `hermes` via `scripts/sync.py deploy`.

### Trade-offs & Mitigations
- Automated credential probing risks account lockouts if run over large candidate lists; mitigated by requiring small, known candidate sets (typically 2–5 items) and halting immediately on lockout status codes.
- Vault/API examples require careful suppression of verbose HTTP flags (`curl -v`, `set -x`); explicitly enforced in the skill's non-negotiable guardrails.
