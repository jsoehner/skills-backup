# Connection Reference

Detailed authentication and connection procedures for SSH and Web UI.

## SSH

### Key-based authentication (preferred)

Generate a dedicated maintenance keypair (never reuse a personal key):

```bash
ssh-keygen -t ed25519 -f ~/.ssh/pf_maint_ed25519 -N '' -C "agent@pf-maint"
```

Install the public key. pfSense stores authorized keys in its own config, but
the effective file for root is `/root/.ssh/authorized_keys`. Two install paths:

1. **Web UI**: System → User Management → edit user → "Authorized SSH keys"
   textarea. NOTE: this field has been observed to silently drop on save —
   always verify by re-reading the page or testing login.
2. **Direct append** (works immediately, but pfSense may overwrite on
   reboot/config restore):

```bash
mkdir -p /root/.ssh && chmod 700 /root/.ssh
echo '<PUBLIC_KEY>' > /root/.ssh/authorized_keys
chmod 600 /root/.ssh/authorized_keys
```

If `/root/.ssh` does not exist, create it (it is not present by default).

### Host key algorithm negotiation

Modern OpenSSH clients (Windows OpenSSH 9.x, OpenSSH 9.5+) may fail to
negotiate with pfSense servers offering older key types. Symptoms in server
logs:

```
Unable to negotiate with <ip> port <p>: no matching host key type found.
Their offer: ecdsa-sha2-nistp256,ecdsa-sha2-nistp384,ecdsa-sha2-nistp521
```

Fix by forcing compatible algorithms on the client:

```bash
ssh -o HostKeyAlgorithms=+ssh-ed25519 -o PubkeyAcceptedAlgorithms=+ssh-ed25519 \
    -i ~/.ssh/pf_maint_ed25519 user@host "<cmd>"
```

### sshguard awareness

pfSense runs `sshguard`, which blocks an IP after repeated failed auth
attempts (typically 120–960 seconds). A loop of failed key attempts will get
your client IP blocked, producing connection resets that look like network
issues. If blocked:

- Wait out the block, or
- Clear it via the Web UI / `pfctl` table, or
- Fix the auth problem first so attempts stop.

Check blocks in: Status → System Logs → System, or `/var/log/system.log`
(grep `sshguard`).

### Interactive console menu

SSH login drops into a numbered console menu (interfaces, reboot, shell, etc.).
Option `8` opens a root shell. For automation, always pass a command as the
ssh argument so no interactive menu is triggered.

## Web UI

### Base URL

Typically plain HTTP on the LAN address (e.g. `http://192.168.x.254`). Do not
assume HTTPS — many pfSense LAN deployments are HTTP-only. If HTTPS is
enforced, adjust accordingly.

### CSRF two-step login

1. `GET` any page (e.g. `/index.php`). Capture:
   - Session cookie (from response headers).
   - CSRF token via regex `var csrfMagicToken = "([^"]+)"`.
2. `POST` form fields including `csrftoken=<token>`, plus login fields
   `usernamefld`, `passwordfld`, `login`.
3. Re-capture the CSRF token after each login (it rotates).

### Helper script usage

`scripts/pfs.ps1` implements this flow. Credentials come from environment
variables:

```powershell
$env:PFS_USER = 'admin'
$env:PFS_PASS = '...'   # set per-session, never committed

# GET a page raw
& .\scripts\pfs.ps1 -Uri 'http://<host>/system_usermanager.php' -Raw

# POST a form (CSRF auto-injected)
& .\scripts\pfs.ps1 -Uri 'http://<host>/some_page.php' -Method POST `
    -Body @{ field1 = 'value1'; field2 = 'value2' }
```

### PowerShell quoting rules

- Wrap remote shell commands in **single quotes** so PowerShell does not
  interpolate `$var` or `$(...)`.
- Avoid nested double quotes inside the remote command.
- When a remote command contains `|`, `;`, or `$`, single-quoting the whole
  argument is mandatory.
