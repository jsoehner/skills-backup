---
name: pfsense-management
description: >
  Orchestrate pfSense firewall management over SSH (CLI) or the Web UI (HTTP),
  covering configuration inspection and modification, log analysis, DDNS, cron,
  users, interfaces, firewall rules, and diagnostics. Trigger when the user asks
  to manage, inspect, debug, or change pfSense settings, firewall rules, DDNS,
  VPN, interfaces, gateways, logs, or diagnostics. Keywords: pfSense, firewall,
  FreeBSD, pfctl, CARP, IPsec, OpenVPN, DDNS, dyndns, WAN, LAN, gateway,
  firewall rules, aliases, NAT, shaper, captive portal, unbound, DHCP.
---

# pfSense Management

Manage pfSense appliances (CE editions, 2.x series) through three channels, in
order of preference: SSH for scripted/repetitive work, purpose-built playback
scripts for common admin actions, and the Web UI for settings with no CLI or
script equivalent.

## Connection Decision Tree

```
Need to run commands or inspect config?
 ├─ SSH key available and working? ──yes──> SSH (see "SSH Access")
 │    └─ Common admin action? ──> check playback scripts first (see playbook)
 ├─ No SSH but Web UI reachable? ────────> Web UI (see "Web UI Access")
 └─ Neither? ──> Ask user for credentials / console access. STOP.
```

Never guess credentials. Never store them in this skill or in any committed
file. Read them from environment variables or ask the user per session.

## SSH Access (Preferred)

pfSense ships OpenSSH. Recent servers (OpenSSH 9.x+/10.x) may reject the host
key algorithms offered by modern Windows/OpenSSH clients by default. Always
pass explicit algorithm overrides:

```bash
ssh -i "$HOME/.ssh/<key>" \
    -o HostKeyAlgorithms=+ssh-ed25519 \
    -o PubkeyAcceptedAlgorithms=+ssh-ed25519 \
    -o BatchMode=yes \
    -o ConnectTimeout=10 \
    <user>@<host> "<command>"
```

Rules:
- Use `BatchMode=yes` so failures surface immediately instead of hanging on a
  prompt.
- Quote the remote command with single quotes when it contains `$`, `|`, or
  other shell metacharacters, especially when invoked from PowerShell (which
  otherwise interpolates `$var` and `$(...)` before ssh ever sees them).
- Keep host keys in `~/.ssh/known_hosts` to avoid interactive prompts.
- If the server rejects the key, check `authorized_keys` existence and
  permissions first (see `references/known-gotchas.md`, "SSH key not accepted").

### Non-interactive pattern for PowerShell callers

When driving ssh from PowerShell, wrap the remote command in single quotes and
avoid nested double quotes. Example:

```powershell
ssh -i $HOME/.ssh/pf_key -o BatchMode=yes admin@192.168.1.1 `
  'grep -n dyndns /etc/crontab; ls /etc/cron.d/'
```

## Web UI Access (Fallback)

pfSense Web UI is often plain HTTP on LAN addresses. Authentication is a
two-step CSRF flow:

1. `GET /index.php` (or any page) → capture session cookie + CSRF token.
   The token appears in page source as `var csrfMagicToken = "([^"]+)"`.
2. `POST` form data including the captured token as `csrftoken`.

For scripted use, maintain a helper that re-authenticates and refreshes the
CSRF token on every invocation (each shell/tool call is a fresh process). See
`scripts/pfs.ps1` for a reusable implementation that reads credentials from
environment variables (`PFS_USER`, `PFS_PASS`) — never hardcode them.

### Critical Web UI gotchas

- **User manager POSTs silently drop fields.** Editing a user via
  `system_usermanager.php?act=edit&userid=N` and POSTing a partial form can
  return HTTP 200 while discarding fields (notably `authorizedkeys`). Always
  scrape current values, preserve every field, and verify the change landed by
  re-reading the page.
- **Some pages are JS/AJAX-rendered** (interfaces, routes). Their data may not
  be readable from raw HTML; prefer SSH or the config file for those.
- **Log viewer** is `/status_logs.php?logfile=<name>` (system, auth, filter,
  vpn, dhcpd, etc.), not `/diag_logs.php`.

## Core Operations

### Read configuration
The authoritative config is `/cf/conf/config.xml` (XML). Read it over SSH:

```bash
grep -n '<section_name>' /cf/conf/config.xml
sed -n 'START,ENDp' /cf/conf/config.xml
```

Map logical settings to XML sections using `references/config-structure.md`.

### Modify configuration
Three paths, in order of preference:

1. **Playback script** — check `references/automation-playbook.md` first; many
   admin actions have a purpose-built, safe script (`pfSsh.php playback <name>`).
2. **Web UI** — for single changes; let pfSense regenerate derived files.
3. **PHP config API** — `config_set_path()` + `write_config()` for custom
   changes. `write_config()` auto-backs up and logs the change. Never hand-edit
   `/etc/crontab` (see `references/known-gotchas.md`, "cron").

After any change, verify by re-reading state, not by trusting the HTTP 200.

### View logs
```bash
tail -n 50 /var/log/system.log
grep -i '<keyword>' /var/log/system.log
```
Web UI equivalent: `status_logs.php?logfile=<name>`.

### Scheduled jobs (cron)
`/etc/crontab` is **auto-regenerated** by pfSense — never edit it. Add jobs as
files in `/etc/cron.d/`:

```bash
printf '*/10 * * * * root /path/to/command\n' > /etc/cron.d/<jobname>
chown root:wheel /etc/cron.d/<jobname>
chmod 644 /etc/cron.d/<jobname>
```

Verify the cron daemon is running (`ps ax | grep /usr/sbin/cron`) and test the
job manually before relying on it.

### DDNS (dynamic DNS)
pfSense DDNS clients live in the `<dyndnses>` config section and are processed
by the `updatedns` class. Key behaviors (see `references/known-gotchas.md`,
"DDNS"):

- Updates are **event-driven** (boot, config apply, interface link change) plus
  a daily cron at 01:01. Behind double-NAT, public IP changes produce no link
  event, so records can sit stale for up to 24h.
- To force frequent re-checks, add a `/etc/cron.d/` job running
  `/etc/rc.dyndns.update all`.
- `dyndnsCheckIP` fetches the *public* IP via an external check service when
  the interface address is private — it works correctly behind NAT.

## Safety Rules

| Rule | Reason |
| :--- | :--- |
| Explore read-only first; confirm before any write | A bad firewall rule can lock you out |
| Never blind-POST a partial form to pfSense | Silent field drops corrupt config |
| Never edit `/etc/crontab` directly | Regenerated on every config apply |
| Never commit secrets to this skill or repo | Public skill repos leak credentials |
| Always verify changes by re-reading state | HTTP 200 ≠ applied |
| Keep a backup before major changes | `diag_backup.php` or `config.xml` copy |
| Confirm before running playback scripts | They run as root with no prompt |

## Reference Files

- `references/connection.md` — detailed SSH/Web UI auth, helper script usage
- `references/webui-page-map.md` — categorized map of all Web UI pages
- `references/config-structure.md` — config.xml section map
- `references/cli-commands.md` — useful on-device shell commands
- `references/automation-playbook.md` — playback scripts, PHP config API, service control, packages, privileges
- `references/smtp-notifications.md` — SMTP/notification diagnosis, M365/Outlook auth deprecation
- `references/known-gotchas.md` — hard-won pitfalls and fixes
- `references/site-profile.md` — environment-specific facts (fill per site)
- `scripts/pfs.ps1` — reusable Web UI helper (credentials via env vars)

## Anti-Patterns

| Never | Instead |
| :--- | :--- |
| Hardcode passwords/tokens in scripts | Read from env vars or prompt per session |
| Assume a Web UI POST succeeded | Re-read the page and confirm the value changed |
| Edit `/etc/crontab` by hand | Create a file in `/etc/cron.d/` |
| Trust "no error output" as success | Check exit code and verify state |
| Run destructive commands unconfirmed | Confirm with the user first (see accidental-data-loss skill) |
