# ADR-0020: `bitwarden-cli` Zero-Exposure Agent Secret Injection Architecture

- **Status:** Accepted
- **Date:** 2026-12-19
- **Deciders:** Jeff Soehner
- **Related:** [ADR-0006](0006-repository-security-posture-hardening.md), [ADR-0016](0016-fork-guardrail-and-preflight-memory-protocol.md), `okf:bitwarden_cli_agent_zero_exposure_session_pattern`

## Context
AI coding agents execute each shell tool invocation in an isolated subshell. As a result, running `export BW_SESSION="..."` in the user's interactive terminal does not persist into subsequent agent commands. Conversely, pasting `BW_SESSION`, master passwords, or vault secrets into chat exposes live credentials inside conversation transcripts and LLM context windows.

## Decision
Introduce a dedicated, self-contained `bitwarden-cli` skill ([bitwarden-cli/SKILL.md](../../bitwarden-cli/SKILL.md)) that standardizes zero-exposure Bitwarden secret injection on Linux workstations:

1. **RAM-Backed Session Handoff (`tmpfs`):** The user unlocks Bitwarden in their own local terminal and writes the raw session key to `/run/user/$(id -u)/bw_session` (`chmod 600`), which resides in `$XDG_RUNTIME_DIR` (`tmpfs` RAM), is never persisted to disk or Git, and is automatically cleared on reboot.
2. **Zero-Echo Runtime Injection:** Agents verify session health (`stat` + `bw status`) without printing the session key and inject fetched secrets directly into target command environments inside subshells (`TARGET_SECRET="$(BW_SESSION="$(cat ...)" bw get password "<item>")" <cmd>`).
3. **Leak-Prevention & Rotation Guardrails:** Agents never `echo`/`printf` secret values, avoid verbose/debug flags (`set -x`, `curl -v`) on commands receiving injected secrets, immediately instruct the user to rotate (`bw lock` + fresh unlock) if a `BW_SESSION` is ever accidentally pasted in chat, and recommend Bitwarden Secrets Manager (`bws`) with project-scoped read-only Machine Accounts for least-privilege isolation.
4. **Explicit Teardown:** Sessions are closed cleanly via `bw lock && rm -f "/run/user/$(id -u)/bw_session"`.

## Workflow Diagram

```mermaid
sequenceDiagram
    participant User as User Terminal
    participant Tmpfs as "/run/user/<uid>/bw_session (tmpfs 600)"
    participant Agent as AI Agent Subshell
    participant BW as Bitwarden CLI (bw)
    participant Cmd as Target Command

    User->>BW: "bw unlock --raw" (master password stays local)
    BW-->>Tmpfs: Write raw BW_SESSION (RAM only, chmod 600)
    Agent->>Tmpfs: Read BW_SESSION inside subshell (no echo)
    Agent->>BW: "bw get password <item>" (captured in env var)
    BW-->>Cmd: Inject secret directly into target env/stdin
    Cmd-->>Agent: Return non-secret command status/output
    User->>BW: "bw lock && rm -f bw_session" (teardown)
```

## Consequences
### Positive
- Master passwords, `BW_SESSION` keys, and vault secret values never enter chat transcripts or persistent disk storage.
- Works seamlessly across isolated agent subshells on Linux workstations.
- Progressive disclosure keeps the skill out of always-on context until Bitwarden workflows are requested.

### Trade-offs & Mitigations
- Unlocking a personal vault (`bw`) grants the unlocked session broad vault visibility; mitigate by preferring Bitwarden Secrets Manager (`bws`) with scoped Machine Accounts when available and running `bw lock && rm -f` immediately after use.
- Commands that log their own environment or HTTP headers on error could still expose injected values; mitigate by suppressing verbose/debug flags (`set -x`, `curl -v`) on secret-bearing invocations.
