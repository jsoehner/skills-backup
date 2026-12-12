# Automation Playbook

The full management surface of pfSense CE 2.x, beyond raw SSH and the Web UI.
Three channels, in order of preference:

1. **Playback scripts** — official, safe, purpose-built automation
   (`pfSsh.php playback <name> [args]`).
2. **PHP config API** — `config_set_path()` + `write_config()` for custom
   changes not covered by a playback script.
3. **Web UI / raw shell** — fallback.

---

## 1. Playback Scripts (`/etc/phpshellsessions/`)

Run non-interactively over SSH:

```bash
/usr/local/sbin/pfSsh.php playback <name> [args...]
```

They are PHP scripts executed by `pfSsh.php`. Verified working non-interactively
(e.g. `playback gatewaystatus` returns a table and exit 0).

### Service control

```bash
pfSsh.php playback svc start <service>
pfSsh.php playback svc stop <service>
pfSsh.php playback svc restart <service>
pfSsh.php playback svc status <service>
# OpenVPN needs mode + id:
pfSsh.php playback svc restart openvpn server 2
# Captive portal needs zone:
pfSsh.php playback svc stop captiveportal zone1
```

Backed by `service_control_start/stop/restart` and
`find_service_by_name` in `/etc/inc/service-utils.inc`.

### SSH & Web GUI

| Script | Effect |
| :--- | :--- |
| `enablesshd` | Sets `system/ssh/enable=enabled`, `write_config`, `send_event("service reload sshd")` |
| `resetwebgui` | Resets theme→pfSense.css, dashboard→2 cols, widgets→System Info+Interfaces |
| `disablereferercheck` | Sets `system/webgui/nohttpreferercheck=true` |
| `generateguicert [hostname]` | Generates a Web GUI cert, sets `system/webgui/ssl-certref` |

### Packages

| Script | Effect |
| :--- | :--- |
| `listpkg` | Lists installed packages from `installedpackages/package` |
| `installpkg <name>` | Runs `pfSense-upgrade -y -i <pkg>` |
| `uninstallpkg <name>` | Runs `pfSense-upgrade -y -r <pkg>` |
| `removepkgconfig` | Removes package config |

### Network & HA

| Script | Effect |
| :--- | :--- |
| `restartallwan` | Brings down/up all WAN gateways, restarts DHCP where enabled |
| `restartdhcpd` | `killall dhcpd` + `services_dhcpd_configure()` |
| `restartipsec` | `ipsec_configure(true)` |
| `enablecarp` / `disablecarp` | Toggle CARP across all VIPs |
| `enablecarpmaint` / `disablecarpmaint` | CARP maintenance mode |

### Emergency & debug

| Script | Effect |
| :--- | :--- |
| `enableallowallwan` | **Emergency lockout recovery**: deletes `interfaces/wan/blockpriv` + `blockbogons`, writes config |
| `externalconfiglocator` | Includes `/etc/ecl.php` |
| `pfanchordrill` | Dumps pf anchors via `pfctl -a` (debug) |
| `pftabledrill` | Lists pf tables via `pfctl -sT` (debug) |
| `removeshaper` | Deletes `shaper/queue` |
| `changepassword` | Interactive admin password change (uses `stty -echo`) |
| `gitsync` | Git-based config sync (large script) |
| `upgradeconfig` | Config format upgrade |
| `cryptconfig` | Config encryption |

> **Warning:** `enableallowallwan` and `removeshaper` are destructive to
> security posture. Confirm before running.

---

## 2. PHP Config API (canonical change pattern)

This is the pattern every playback script uses. Replicate it for custom changes:

```php
<?php
require_once("config.inc");
config_read_file(true);                 // load current config into memory
config_set_path('system/ssh/enable', 'enabled');   // or config_del_path()
write_config('agent: descriptive reason');          // persists + backs up + logs
send_event('service reload sshd');      // apply the change
```

Run a script file with the pfSense PHP interpreter (same shebang pfSense uses):

```sh
#!/usr/local/bin/php-cgi -f
```

### Persistence API (`/etc/inc/config.lib.inc`)

| Function | Purpose |
| :--- | :--- |
| `write_config($desc, $backup=true, $write_config_only=false)` | Writes config.xml, auto-backs up, logs revision + change. Returns `-1` on failure. |
| `backup_config()` | Creates a config backup. |
| `restore_backup($file_or_array)` | Restores config (handles RRD, SSH keys, etc.). |
| `config_get_path($path, $default=null)` | Read a config value. |
| `config_set_path($path, $value, $default=null)` | Set a config value. |
| `config_del_path($path)` | Delete a config value. |

`write_config()` details:
- Automatically calls `backup_config()` first (unless `$backup=false`).
- Adds a revision entry with the description; logs `Configuration Change: <desc>`.
- Honors the "User – Config: Deny Config Write" privilege.
- Special description flags: `-MaNuAlBaCkUp` (force manual backup),
  `-NoReMoTeBaCkUp` (skip AutoConfigBackup upload).
- Calling it with no description logs a `WARNING`.

**Always pass a meaningful description** — it becomes the audit trail entry.

---

## 3. Privilege / Permission System

Every Web UI page declares a `##|+PRIV ... ##|-PRIV` block (213 pages) that maps
to a privilege defined in `/etc/inc/priv.defs.inc`:

```php
$priv_list['page-diagnostics-command'] = array(
    'name'  => gettext("WebCfg - Diagnostics: Command"),
    'descr' => ...,
    'warn'  => 'standard-warning-root',
    'match' => array('diag_command.php*'),
);
```

- `match` is a glob of pages the privilege covers.
- `userHasPrivilege($user, $privilege)` checks access.
- Privileges are assigned to users/groups via the Web UI
  (System → User Manager → privileges) and stored in the user's `priv` field.
- To audit what a user can do, read their `priv` list and map against
  `priv.defs.inc`.

Useful for: understanding why an action is denied, building least-privilege
automation accounts, auditing access.

---

## 4. Diagnostics: Command page (shell + PHP execution)

`diag_command.php` (Web UI: Diagnostics → Command) executes arbitrary input:

- **Shell mode**: `exec($_POST['txtCommand'] . ' 2>&1', $output)`.
- **PHP mode**: writes the user's PHP to a temp file and runs
  `/usr/local/bin/php -s -d zend.exception_ignore_args=0 ... <tmpfile>`.

This is extremely powerful and extremely dangerous — it is root shell access via
the Web UI. Prefer SSH. If used, treat it as a root shell: never run untrusted
input, and confirm every destructive command with the user first.

---

## 5. Choosing a channel

| Task | Best channel |
| :--- | :--- |
| Start/stop/restart a service | `playback svc` |
| Enable SSH / reset Web GUI | `playback enablesshd` / `resetwebgui` |
| Install/remove a package | `playback installpkg` / `uninstallpkg` |
| Read gateway/DHCP/IPsec state | `playback gatewaystatus` or SSH `pfctl`/`ifconfig` |
| Change a config value | Web UI, or PHP API (`config_set_path`+`write_config`) |
| Recover from WAN lockout | `playback enableallowallwan` (confirm first) |
| Bulk config read | SSH `grep`/`sed` on `/cf/conf/config.xml` |
| Audit user privileges | Read `priv.defs.inc` + user `priv` field |

---

## 6. Safety

- Playback scripts run as **root**. There is no confirmation prompt.
- Destructive scripts (`enableallowallwan`, `removeshaper`, `disablecarp`)
  change security posture — confirm with the user before running.
- `write_config()` auto-backs up, but still snapshot `config.xml` manually
  before risky custom PHP changes.
- Never feed untrusted input to `diag_command.php` or `playback`.
