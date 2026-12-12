# pfSense CLI Commands

Useful on-device shell commands (run via SSH or the console menu option 8).

## Firewall / pf

```bash
pfctl -si                    # State/interface info
pfctl -sn                    # NAT rules
pfctl -sr                    # Filter rules
pfctl -ss                    # State table
pfctl -f /etc/rc.conf        # Reload firewall
pfctl -k <ip>                # Kill states for an IP
pfctl -t <table> -T add <ip> # Add to a pf table
pfctl -t <table> -T show     # Show pf table
```

## Routing / interfaces

```bash
ifconfig -a                  # All interfaces
netstat -rn                  # Routing table
route get <ip>               # Route to an IP
arp -a                       # ARP table
sockstat -4                  # IPv4 sockets
```

## Logs

```bash
tail -n 50 /var/log/system.log
tail -n 50 /var/log/filter.log
tail -n 50 /var/log/auth.log
grep -i '<keyword>' /var/log/system.log
```

Log files: `system.log`, `filter.log`, `auth.log`, `dhcpd.log`, `ipsec.log`,
`vpn.log` (OpenVPN), `unbound.log`, `ntpd.log`, `lighttpd/`, `nginx/`.

## Services / processes

```bash
ps ax | grep <name>          # Find a process
service <name> status        # Service status (FreeBSD rc.d)
service <name> restart       # Restart a service
```

Common services: `cron`, `unbound`, `dnsmasq`, `ntpd`, `openvpn`, `ipsec`,
`snmpd`, `miniupnpd`, `haproxy`, `pfblockerng`.

## Cron

```bash
crontab -l                   # User crontab (usually empty on pfSense)
cat /etc/crontab             # System crontab (AUTO-GENERATED — do not edit)
ls /etc/cron.d/              # Drop-in cron files (safe to add)
ps ax | grep /usr/sbin/cron  # Verify cron daemon running
```

## Configuration

```bash
cat /cf/conf/config.xml      # Full config (secret — handle carefully)
grep -n '<section>' /cf/conf/config.xml
```

## Diagnostics

```bash
ping -c 4 <host>
traceroute <host>
dig <domain>
nslookup <domain>
tcpdump -i <iface> -n port <port>   # Packet capture
```

## System health review (read-only)

Quick triage of overall appliance health:

```bash
uptime                                        # load + uptime
df -h / /var /cf                              # disk (ZFS datasets)
ps ax -o comm,args | grep -E 'cron|sshd|unbound|dnsmasq|openvpn|ipsec' | grep -v grep
pfctl -si | head -8                           # pf enabled? uptime?
grep -iE 'error|fail|warn|timeout' /var/log/system.log | tail -20
```

The root filesystem is ZFS (`pfSense/ROOT/default`); check `/cf` separately.
Baseline for "healthy": low load, near-empty disk, pf `Status: Enabled`, and no
surge of errors in `system.log`.

## Package-specific

Package CLIs vary. Check:

```bash
ls /usr/local/pkg/
ls /usr/local/bin/ | grep <package>
```

## Notes

- pfSense is FreeBSD-based; most standard FreeBSD/Unix tools are available.
- `pfSsh.php` is an interactive developer shell, but it also dispatches
  playback scripts: `pfSsh.php playback <name>` runs a script from
  `/etc/phpshellsessions/` (see `automation-playbook.md`).
- Always quote remote commands containing `$`, `|`, `;` when invoked from
  PowerShell (single-quote the whole argument).
