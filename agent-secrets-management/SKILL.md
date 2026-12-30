---
name: agent-secrets-management
group: security_compliance
description: "Manage runtime secrets safely for AI agents with zero-exposure patterns across dotfiles, .env files, RAM-backed password-manager session files (Bitwarden bw/bws, 1Password op, rbw, pass, Keychain), and vault APIs (HashiCorp Vault, AWS, GCP, Azure). Use when an agent needs credentials at runtime, must disambiguate multiple secret candidates without stalling, or needs to inject secrets without leaking them into chat, disk, or logs."
---

# Agent Secrets Management (Zero-Exposure Runtime Injection)

Standardized, runtime-safe secrets discovery, disambiguation, injection, and teardown for AI agents operating across isolated shell tool calls.

> **Relationship to sibling skills:** Use `bitwarden-cli` for the concise Bitwarden-only quick reference, and `secrets-management` for CI/CD pipeline secret stores (GitHub Actions, GitLab CI, External Secrets Operator, Terraform). Use **this skill** when an agent needs credentials at runtime from local dotfiles, `.env` files, password-manager session files, or vault APIs without leaking values or stalling on ambiguous candidates.

---

## Core Zero-Exposure Guardrails (Non-Negotiable)

1. **Never ask users to paste secrets or session keys into chat.** Master passwords, API keys, vault tokens, and `BW_SESSION` values belong in local terminals and RAM-backed runtime files only.
2. **Rotate immediately if exposed.** If a secret or session token is accidentally pasted into chat or printed to logs, stop using it and instruct the user to rotate/revoke it immediately (e.g., `bw lock` + fresh unlock, revoke Vault token, rotate API key).
3. **Never print secret values.** Do **not** run `cat` on `.env` or `~/.credentials`, and never run `echo`, `printf`, `env`, `printenv`, `set -x`, `curl -v`, or debug flags on commands receiving injected secrets. Inspect **key names, permissions, and byte lengths only**.
4. **Never pass secrets on CLI argv.** Flags like `--password "$PW"` or `-p "$PW"` leak into `/proc/<pid>/cmdline` and `ps aux`. Inject secrets via:
   - Subshell-scoped environment variables (`SECRET="$val" <cmd>`),
   - Stdin / file descriptor pipes, or
   - Ephemeral `chmod 600` files on RAM-backed `tmpfs` (`/run/user/$(id -u)/` or `$XDG_RUNTIME_DIR`), unlinked unconditionally in `trap`/`finally`.
5. **Enforce least privilege.** Prefer scoped, read-only machine accounts and short-lived tokens (e.g., `bws`, Vault AppRole/OIDC, 1Password service accounts, cloud IAM workload identity) over full personal vault unlocks.

---

## Tiered Discovery & Injection Playbook

Always check layers in order from least invasive / most scoped to broadest, inspecting **metadata only** (existence, permissions, key names):

```mermaid
flowchart TD
    A["Need Runtime Credential"] --> B["Layer 1: Process Env & .env Files"]
    B -->|"Missing / insufficient"| C["Layer 2: Dotfiles & Restricted Auth Files"]
    C -->|"Missing / failed auth"| D["Layer 3: Password Manager Session Files & CLIs"]
    D -->|"Missing / CI / dynamic"| E["Layer 4: Vault & Cloud Secret Manager APIs"]
    B & C & D & E --> F{"Multiple Candidates?"}
    F -->|"Yes"| G["Read-Only Zero-Echo Disambiguation Probe"]
    F -->|"No"| H["Subshell-Scoped Zero-Echo Injection"]
    G --> H
    H --> I["Teardown: Unlink tmpfs Files & Lock/Revoke Sessions"]
```

---

### Layer 1: Process Environment & `.env` / `.env.*` Files

**Inspect key names and file posture (never values):**
```bash
ls -la .env* 2>/dev/null || true
grep -E '^[A-Za-z_][A-Za-z0-9_]*=' .env 2>/dev/null | cut -d= -f1
git check-ignore -v .env 2>/dev/null || echo "WARNING: check .gitignore for .env!"
```

**Load strictly inside a subshell (avoids leaking vars into parent shells):**
```bash
(
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
  <target-command>
)
```

- Enforce `chmod 600 .env` and confirm `.env` is ignored by Git and caught by secret scanners (e.g., `gitleaks`).
- Keep `.env.example` committed with **placeholder key names only**.

---

### Layer 2: Dotfiles & Restricted Auth Files

Common workstation credential files:
- `~/.credentials` (CIFS / SMB `username=`, `password=`, `domain=`)
- `~/.netrc` (HTTP / FTP / Git)
- `~/.pgpass` (PostgreSQL, requires `0600`)
- `~/.aws/credentials` (AWS profiles)
- `~/.config/<app>/` token caches (e.g., MSAL / OAuth token JSON files)

**Inspect permissions and key names only (never dump contents):**
```bash
for f in ~/.credentials ~/.netrc ~/.pgpass ~/.aws/credentials; do
  [ -f "$f" ] && stat -c '%a %s bytes %n' "$f"
done
[ -f ~/.credentials ] && grep -E '^[A-Za-z_]+=' ~/.credentials | cut -d= -f1
```

**Create ephemeral `tmpfs` auth files safely when a CLI expects `-A <file>` (e.g., `smbclient`):**
```bash
CRED_FILE="$(mktemp -p "/run/user/$(id -u)" agent_cred.XXXXXX)"
trap 'rm -f "$CRED_FILE"' EXIT
chmod 600 "$CRED_FILE"
{
  printf 'username=%s\n' "$USER_VAL"
  printf 'password=%s\n' "$PASS_VAL"
  printf 'domain=%s\n' "$DOMAIN_VAL"
} > "$CRED_FILE"
smbclient "//host/share" -A "$CRED_FILE" -W "$DOMAIN_VAL" < commands.txt
```

- Prefer `chmod 600` on persistent dotfiles; warn the user if permissions are group- or world-readable (`%a != 600`).

---

### Layer 3: Password Manager Session Files & CLIs

AI agents execute each shell tool call in a fresh subshell, so an interactive `export BW_SESSION=...` does **not** persist across calls. Use a RAM-backed `tmpfs` runtime session file (`$XDG_RUNTIME_DIR`, auto-cleared on reboot, never written to disk or Git).

#### Bitwarden (`bw` / `bws`)
1. **User-side local unlock (if locked):**
   ```bash
   install -m 600 /dev/null "/run/user/$(id -u)/bw_session" && bw unlock --raw > "/run/user/$(id -u)/bw_session"
   ```
2. **Agent-side verification (no token printed):**
   ```bash
   SESSION_FILE="/run/user/$(id -u)/bw_session"
   stat -c '%a %s bytes %n' "$SESSION_FILE"
   BW_SESSION="$(cat "$SESSION_FILE")" bw status
   ```
3. **Subshell-scoped injection (never `--password`):**
   ```bash
   (
     SESSION_FILE="/run/user/$(id -u)/bw_session"
     ITEM_ID="<item-uuid>"
     TARGET_USER="$(BW_SESSION="$(cat "$SESSION_FILE")" bw get username "$ITEM_ID")" \
     TARGET_PASS="$(BW_SESSION="$(cat "$SESSION_FILE")" bw get password "$ITEM_ID")" \
     <target-command>
   )
   ```
4. **Least-privilege alternative (`bws` — Bitwarden Secrets Manager):**
   Store a project-scoped read-only Machine Account token in `/run/user/$(id -u)/bws_token` (`chmod 600`) and run:
   ```bash
   BWS_ACCESS_TOKEN="$(cat "/run/user/$(id -u)/bws_token")" bws secret get "<secret-id>" | jq -r '.value'
   ```
   (Capture directly into the target command's env var inside a subshell; never print.)

#### 1Password (`op`), `rbw`, `pass`, and OS Keychains
- **1Password (`op`):** Use `op run --env-file=.env.op -- <command>` with `op://vault/item/field` references, or store `OP_SERVICE_ACCOUNT_TOKEN` in `/run/user/$(id -u)/op_token` (`chmod 600`):
  ```bash
  OP_SERVICE_ACCOUNT_TOKEN="$(cat "/run/user/$(id -u)/op_token")" \
    op read "op://Private/db-prod/password" # capture into env var, never print
  ```
- **Unofficial Bitwarden daemon (`rbw`):** `rbw unlocked && rbw get "<item>"` (capture directly into env var).
- **GPG password store (`pass`):** `pass show path/to/secret | head -n 1` (capture directly into env var).
- **Linux Secret Service / macOS Keychain:**
  - Linux: `secret-tool lookup service "<svc>" account "<acct>"`
  - macOS: `security find-generic-password -s "<svc>" -a "<acct>" -w`

---

### Layer 4: Vault & Cloud Secret Manager APIs

Always enforce TLS certificate verification (never `-k` / `verify=False`) and capture responses directly into variables inside a subshell.

#### HashiCorp Vault (CLI & Direct HTTPS API)
- **CLI (KV v2):**
  ```bash
  VAULT_TOKEN="$(cat "/run/user/$(id -u)/vault_token")" \
    vault kv get -field=password secret/app/db # capture directly into env var
  ```
- **Direct HTTPS API (zero-echo, no `curl -v`):**
  ```bash
  (
    TOKEN_FILE="/run/user/$(id -u)/vault_token"
    DB_PASS="$(
      curl -sf --fail-with-body \
        -H "X-Vault-Token: $(cat "$TOKEN_FILE")" \
        "${VAULT_ADDR}/v1/secret/data/app/db" | jq -r '.data.data.password'
    )" <target-command>
  )
  ```
- **Short-lived token issuance:** Prefer AppRole (`POST /v1/auth/approle/login`) or OIDC/JWT login writing the leased token to `/run/user/$(id -u)/vault_token` (`chmod 600`), and revoke it (`POST /v1/auth/token/revoke-self`) on teardown.

#### Cloud Secret Managers
- **AWS Secrets Manager:**
  ```bash
  SECRET_VAL="$(aws secretsmanager get-secret-value --secret-id "prod/app/db" --query SecretString --output text)" <target-command>
  ```
- **GCP Secret Manager:**
  ```bash
  SECRET_VAL="$(gcloud secrets versions access latest --secret="app-db-pass")" <target-command>
  ```
- **Azure Key Vault:**
  ```bash
  SECRET_VAL="$(az keyvault secret show --vault-name "<vault>" --name "app-db-pass" --query value -o tsv)" <target-command>
  ```

---

## Anti-Stalling Pattern: Multi-Candidate Disambiguation (Zero-Echo Probe)

When multiple vault items, dotfiles, usernames, or domains/workgroups exist for the same target service, **do not guess and do not stall waiting for human memory** when you can safely run a **read-only** authentication probe.

1. List candidate metadata **only** (item ID, title, username, password length — never password values).
2. Run a read-only check against the target service (e.g., `smbclient -c "dir"`, `curl -sf <whoami>`, `psql -c "SELECT 1"`).
3. Emit **only** `[OK]` / `[FAIL]`, item ID, username, domain/scope, and non-secret error code (e.g., `NT_STATUS_LOGON_FAILURE`).
4. Remove every ephemeral `tmpfs` credential file unconditionally in `finally` / `trap`.

```python
import os, pathlib, subprocess, tempfile

def probe_smb_candidates(candidates, host, share, workgroups):
    """candidates: list of (label, item_id, username, password) — NEVER printed."""
    runtime_dir = f"/run/user/{os.getuid()}"
    for label, item_id, user, pw in candidates:
        for wg in workgroups:
            fd, cred_path = tempfile.mkstemp(prefix="probe_", dir=runtime_dir)
            try:
                os.chmod(cred_path, 0o600)
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    f.write(f"username={user}\npassword={pw}\ndomain={wg}\n")
                p = subprocess.run(
                    ["smbclient", f"//{host}/{share}", "-A", cred_path, "-W", wg, "-c", "dir"],
                    capture_output=True, text=True, timeout=15,
                )
                ok = p.returncode == 0 and "NT_STATUS_" not in (p.stdout + p.stderr)
                status = "[OK]  " if ok else "[FAIL]"
                reason = "auth_ok" if ok else next(
                    (l.strip() for l in (p.stdout + "\n" + p.stderr).splitlines() if "NT_STATUS_" in l),
                    f"rc={p.returncode}",
                )
                print(f"{status} {label} id={item_id[:8]} user={user} len={len(pw)} wg={wg} -> {reason}")
            finally:
                try:
                    os.unlink(cred_path)
                except OSError:
                    pass
```

> **Account-lockout safety:** Only probe a small, known candidate set (typically 2–5 items) to avoid triggering lockouts or rate limits. Stop immediately once an account lockout status appears.

---

## Lifecycle & Teardown Sequence

```mermaid
sequenceDiagram
    participant User as "User Terminal"
    participant Tmpfs as "/run/user/<uid>/* (tmpfs 600)"
    participant Agent as "AI Agent Subshell"
    participant Store as "Dotfile / Vault / PM"
    participant Target as "Target Service"

    User->>Store: "Unlock or issue short-lived token (local only)"
    Store-->>Tmpfs: "Write session/token (RAM only, chmod 600)"
    Agent->>Tmpfs: "Verify mode & size (stat only, no echo)"
    Agent->>Store: "Fetch secret inside subshell (no argv leak)"
    Store-->>Target: "Read-only probe (if >1 candidate), then execute"
    Target-->>Agent: "Return non-secret status / output"
    Agent->>Tmpfs: "Unlink ephemeral auth files (trap / finally)"
    User->>Store: "Lock PM / revoke leased token & rm session file"
```

**Teardown commands after task completion:**
```bash
# Bitwarden
bw lock && rm -f "/run/user/$(id -u)/bw_session" "/run/user/$(id -u)/bws_token"

# HashiCorp Vault (revoke leased token, then remove)
[ -f "/run/user/$(id -u)/vault_token" ] && \
  VAULT_TOKEN="$(cat "/run/user/$(id -u)/vault_token")" vault token revoke -self && \
  rm -f "/run/user/$(id -u)/vault_token"

# 1Password / ephemeral files
rm -f "/run/user/$(id -u)/op_token" "/run/user/$(id -u)"/agent_cred.* "/run/user/$(id -u)"/probe_*
```
