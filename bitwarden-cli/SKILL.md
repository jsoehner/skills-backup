---
name: bitwarden-cli
description: >-
  Connect to Bitwarden (bw or bws) and inject vault secrets into local commands
  without exposing master passwords, BW_SESSION keys, or secret values in chat
  or command output. Use when the user asks to use Bitwarden secrets, unlock a
  Bitwarden session, or run commands needing Bitwarden-stored credentials.
---

# Bitwarden CLI Zero-Exposure Secret Injection

Use this workflow whenever a task requires credentials stored in Bitwarden.

## Core Security Guardrails
- **Never ask the user to paste** master passwords, API keys, `BW_SESSION`, or vault secrets into chat.
- **If `BW_SESSION` is accidentally pasted into chat**, immediately instruct the user to rotate it (`bw lock` followed by a fresh unlock) and do not reuse the exposed token.
- **Never print secrets or session keys** to stdout/stderr (`echo`, `printf`, `env`, `set -x`, `curl -v`, or debug logging on commands receiving injected secrets).
- **Least privilege:** Prefer Bitwarden Secrets Manager (`bws`) with a read-only, project-scoped Machine Account when available instead of unlocking a full personal vault.

## Step 1: Check CLI & Existing Session
Verify which CLI is installed and whether a runtime session file already exists without reading its contents:

```bash
command -v bw bws rbw || true
SESSION_FILE="/run/user/$(id -u)/bw_session"
[ -f "$SESSION_FILE" ] && stat -c '%a %s bytes %n' "$SESSION_FILE" && BW_SESSION="$(cat "$SESSION_FILE")" bw status || bw status
```

## Step 2: User-Side Local Unlock (If Locked)
Because each agent tool call runs in a fresh shell, instruct the user to run this in their **own terminal** to store the session key in the RAM-backed `tmpfs` runtime directory (`chmod 600`, auto-cleared on reboot):

```bash
install -m 600 /dev/null "/run/user/$(id -u)/bw_session" && bw unlock --raw > "/run/user/$(id -u)/bw_session"
```

After the user confirms, re-run Step 1 to verify `600` permissions, non-zero byte size, and `"status":"unlocked"`.

## Step 3: Zero-Echo Runtime Secret Injection
Inject secrets directly into the target command's environment or stdin without printing them:

```bash
SESSION_FILE="/run/user/$(id -u)/bw_session"
TARGET_SECRET="$(BW_SESSION="$(cat "$SESSION_FILE")" bw get password "<item-name>")" <target-command>
```

For username + password or custom fields, extract via `jq -r` inside the same subshell assignment and pass only to the target command.

## Step 4: Session Teardown
When the task finishes, remind the user (or run if requested) to lock the vault and wipe the runtime session file:

```bash
bw lock && rm -f "/run/user/$(id -u)/bw_session"
```

## Architecture Flow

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
