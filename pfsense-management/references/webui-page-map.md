# pfSense Web UI Page Map

Categorized inventory of Web UI pages (pfSense CE 2.x, ~220 pages). Use this to
locate the right page for a setting, then inspect its form fields over SSH or
by fetching the page.

## System

| Page | Purpose |
| :--- | :--- |
| `system.php` | General setup (hostname, timezone, DNS, notifications) |
| `system_usermanager.php` | Local users |
| `system_usermanager_addprivs.php` | Add user privileges |
| `system_usermanager_passwordmg.php` | Password management |
| `system_usermanager_settings.php` | User manager settings |
| `system_groupmanager.php` | User groups |
| `system_groupmanager_addprivs.php` | Group privileges |
| `system_authservers.php` | Authentication servers (LDAP/RADIUS/TACACS) |
| `system_certmanager.php` | Certificates |
| `system_certmanager_renew.php` | Certificate renewal |
| `system_crlmanager.php` | Certificate revocation lists |
| `system_ca_manager.php` | Certificate authorities |
| `system_gateways.php` | Gateways |
| `system_gateways_edit.php` | Gateway editor |
| `system_gateway_groups.php` | Gateway groups |
| `system_gateway_groups_edit.php` | Gateway group editor |
| `system_routes.php` | Static routes |
| `system_routes_edit.php` | Route editor |
| `system_advanced_admin.php` | Advanced admin (SSH, Web GUI, logging) |
| `system_advanced_firewall.php` | Advanced firewall (state tables, etc.) |
| `system_advanced_misc.php` | Advanced misc |
| `system_advanced_network.php` | Advanced network |
| `system_advanced_notifications.php` | Notification providers |
| `system_advanced_sysctl.php` | sysctl tunables |
| `system_hasync.php` | High availability sync |
| `system_patches.php` | System patches |
| `system_update_settings.php` | Update settings |
| `system_register.php` | AutoConfigBackup registration |
| `system_camanager.php` | CA manager |

## Interfaces

| Page | Purpose |
| :--- | :--- |
| `interfaces.php` | Interface assignment |
| `interfaces_assign.php` | Assign interfaces to ports |
| `interfaces_vlan.php` / `_edit` | VLANs |
| `interfaces_gif.php` / `_edit` | GRE/GIF tunnels |
| `interfaces_gre.php` / `_edit` | GRE tunnels |
| `interfaces_bridge.php` / `_edit` | Bridges |
| `interfaces_lagg.php` / `_edit` | LAGG (link aggregation) |
| `interfaces_qinq.php` / `_edit` | QinQ |
| `interfaces_groups.php` / `_edit` | Interface groups |
| `interfaces_ppps.php` / `_edit` | PPP interfaces |
| `interfaces_wireless.php` / `_edit` | Wireless |

## Firewall

| Page | Purpose |
| :--- | :--- |
| `firewall_rules.php` | Firewall rules |
| `firewall_rules_edit.php` | Rule editor |
| `firewall_aliases.php` | Aliases |
| `firewall_aliases_edit.php` | Alias editor |
| `firewall_aliases_import.php` | Alias import |
| `firewall_nat.php` | NAT rules |
| `firewall_nat_edit.php` | NAT editor |
| `firewall_nat_1to1.php` / `_edit` | 1:1 NAT |
| `firewall_nat_npt.php` / `_edit` | NPT (port forward) |
| `firewall_nat_out.php` / `_edit` | Outbound NAT |
| `firewall_virtual_ip.php` / `_edit` | Virtual IPs (CARP, etc.) |
| `firewall_schedule.php` / `_edit` | Schedules |
| `firewall_shaper.php` | Shaper |
| `firewall_shaper_queues.php` | Queue editor |
| `firewall_shaper_vinterface.php` | Virtual interface shaper |
| `firewall_shaper_wizards.php` | Shaper wizards |
| `easyrule.php` | Easy rule wizard |

## VPN

| Page | Purpose |
| :--- | :--- |
| `vpn_ipsec.php` | IPsec overview |
| `vpn_ipsec_phase1.php` | IKEv1 Phase 1 |
| `vpn_ipsec_phase2.php` | IKEv1 Phase 2 |
| `vpn_ipsec_mobile.php` | Mobile clients |
| `vpn_ipsec_keys.php` / `_edit` | Pre-shared keys |
| `vpn_ipsec_settings.php` | IPsec settings |
| `vpn_openvpn_server.php` | OpenVPN server |
| `vpn_openvpn_client.php` | OpenVPN client |
| `vpn_openvpn_csc.php` | OpenVPN CSC |
| `vpn_openvpn_export.php` | OpenVPN client export |
| `vpn_l2tp.php` | L2TP |
| `vpn_l2tp_users.php` / `_edit` | L2TP users |

## Services

| Page | Purpose |
| :--- | :--- |
| `services_dyndns.php` / `_edit` | Dynamic DNS clients |
| `services_rfc2136.php` / `_edit` | RFC2136 dynamic DNS |
| `services_dhcp.php` / `_edit` | DHCPv4 server |
| `services_dhcp_relay.php` | DHCP relay |
| `services_dhcp_settings.php` | DHCP settings |
| `services_dhcpv6.php` / `_edit` | DHCPv6 server |
| `services_dhcpv6_relay.php` | DHCPv6 relay |
| `services_dhcpv6_settings.php` | DHCPv6 settings |
| `services_dnsmasq.php` / `_edit` | dnsmasq |
| `services_unbound.php` | Unbound DNS resolver |
| `services_unbound_advanced.php` | Unbound advanced |
| `services_unbound_acls.php` | Unbound ACLs |
| `services_unbound_host_edit.php` | Unbound host overrides |
| `services_unbound_domainoverride_edit.php` | Unbound domain overrides |
| `services_ntpd.php` | NTP |
| `services_ntpd_acls.php` | NTP ACLs |
| `services_ntpd_gps.php` | NTP GPS |
| `services_ntpd_pps.php` | NTP PPS |
| `services_snmp.php` | SNMP |
| `services_captiveportal.php` | Captive portal |
| `services_captiveportal_zones.php` | Captive portal zones |
| `services_captiveportal_vouchers.php` | Captive portal vouchers |
| `services_captiveportal_ip.php` | Captive portal IP allow |
| `services_captiveportal_mac.php` | Captive portal MAC allow |
| `services_captiveportal_hostname.php` | Captive portal hostnames |
| `services_checkip.php` / `_edit` | Check IP services |
| `services_pppoe.php` / `_edit` | PPPoE server |
| `services_wol.php` / `_edit` | Wake on LAN |
| `services_igmpproxy.php` / `_edit` | IGMP proxy |
| `services_radvd.php` | Router advertisement daemon |
| `services_acb.php` | AutoConfigBackup |

## Diagnostics

| Page | Purpose |
| :--- | :--- |
| `diag_ping.php` | Ping |
| `diag_traceroute.php` | Traceroute |
| `diag_dns.php` | DNS lookup |
| `diag_reboot.php` | Reboot |
| `diag_halt.php` | Halt |
| `diag_backup.php` | Config backup/restore |
| `diag_confbak.php` | Config backup settings |
| `diag_defaults.php` | Factory reset |
| `diag_command.php` | Run shell command |
| `diag_packet_capture.php` | Packet capture (tcpdump) |
| `diag_pf_info.php` | pf info |
| `diag_pftop.php` | pftop |
| `diag_states_summary.php` | State table summary |
| `diag_dump_states.php` | Dump states |
| `diag_arp.php` | ARP table |
| `diag_ndp.php` | NDP table |
| `diag_routes.php` | Routing table |
| `diag_sockets.php` | Socket status |
| `diag_tables.php` | pf tables |
| `diag_testport.php` | Test port |
| `diag_gmirror.php` | Port mirror |
| `diag_limiter_info.php` | Limiter info |
| `diag_authentication.php` | Authentication logs |
| `diag_smart.php` | SMART status |
| `diag_system_activity.php` | System activity |
| `crash_reporter.php` | Crash reporter |

## Status

| Page | Purpose |
| :--- | :--- |
| `status.php` | Dashboard |
| `status_logs.php` | Log viewer (`?logfile=<name>`) |
| `status_logs_filter.php` | Filter logs |
| `status_logs_filter_dynamic.php` | Dynamic filter logs |
| `status_logs_filter_summary.php` | Filter summary |
| `status_logs_vpn.php` | VPN logs |
| `status_logs_packages.php` | Package logs |
| `status_logs_settings.php` | Log settings |
| `status_gateways.php` | Gateway status |
| `status_gateway_groups.php` | Gateway group status |
| `status_ipsec.php` | IPsec status |
| `status_ipsec_sad.php` | IPsec SAD |
| `status_ipsec_spd.php` | IPsec SPD |
| `status_ipsec_leases.php` | IPsec leases |
| `status_openvpn.php` | OpenVPN status |
| `status_dhcp_leases.php` | DHCPv4 leases |
| `status_dhcpv6_leases.php` | DHCPv6 leases |
| `status_interfaces.php` | Interface status |
| `status_wireless.php` | Wireless status |
| `status_carp.php` | CARP status |
| `status_graph.php` | Traffic graphs |
| `status_queues.php` | Queue status |
| `status_services.php` | Service status |
| `status_ntpd.php` | NTP status |
| `status_unbound.php` | Unbound status |
| `status_upnp.php` | UPnP status |
| `status_monitoring.php` | Monitoring |
| `status_captiveportal.php` | Captive portal status |
| `status_captiveportal_vouchers.php` | Captive portal vouchers |

## Packages (examples)

Package pages follow `<package>_<action>.php` conventions (e.g.
`pfblockerng/`, `acme/`, `haproxy/`). Enumerate installed packages via
`/usr/local/pkg/*.xml` or the config `<installedpackages>` section.

## Notes

- Many pages are JS/AJAX-rendered; raw HTML may not contain the data. Prefer
  SSH or config.xml for programmatic access.
- Edit pages typically use `?act=edit&id=N` or `?act=edit&userid=N` query
  parameters.
- Form field names are visible in page source; scrape before POSTing.
