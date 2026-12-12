# Site Profile

Environment-specific facts for the pfSense instance this skill manages.
**Fill this in per site.** No secrets — never record passwords, tokens,
private keys, or fingerprints here.

## Template

```
Host / LAN IP:        <e.g. 192.168.1.254>
Web UI scheme:        <http or https>
pfSense version:      <e.g. 2.9.2-RELEASE>
Hostname:             <e.g. pfsense.example.local>
WAN topology:         <direct public / double-NAT behind upstream router>
WAN interface:        <e.g. igc0>
LAN interface:        <e.g. igc3>
LAN subnet:           <e.g. 192.168.1.0/24>
Other interfaces:     <list with labels>
DDNS clients:         <count and types, e.g. 1 legacy noip-free + 1 custom>
DDNS hostnames:       <public hostnames>
Installed packages:   <list>
SSH:                  <key-based? host key algorithms needed?>
Cron daemon:          <running?>
```

## Example (anonymized)

```
Host / LAN IP:        192.168.100.254
Web UI scheme:        http (no SSL on LAN)
pfSense version:      2.9.2-RELEASE
Hostname:             pfsense.example.local
WAN topology:         double-NAT (WAN is private 192.168.2.x behind upstream)
WAN interface:        igc0 (192.168.2.x/24 via DHCP)
LAN interface:        igc3 (192.168.100.254/24)
Other interfaces:     opt1 "WIFI" (igc2, 192.168.5.1/24), opt2 "VPN" (ovpns1, 192.168.200.1/24)
DDNS clients:         1 legacy noip-free + 1 custom (DuckDNS-style URL)
DDNS hostnames:       <public hostnames>
Installed packages:   acme, haproxy, miniupnpd, openvpn-client-export, pfblockerng
SSH:                  key-based (ed25519); needs HostKeyAlgorithms=+ssh-ed25519
Cron daemon:          running (/usr/sbin/cron -s)
```

## Notes

- Double-NAT topology is the single most important fact for DDNS behavior —
  see `known-gotchas.md`.
- If the Web UI is HTTP-only, all helper scripts must use `http://`.
- Record which DDNS section (`dyndnses` vs `dnsupdates`) each client lives in.
