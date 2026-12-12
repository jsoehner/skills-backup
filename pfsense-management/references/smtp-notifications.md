# SMTP & Notifications

How pfSense sends alert email, how to diagnose failures, and the current state of
Microsoft 365 / Outlook SMTP authentication.

## Where the config lives

Notification SMTP settings are in `/cf/conf/config.xml` under `<notifications>`:

```xml
<notifications>
  <smtp>
    <ipaddress>...</ipaddress>
    <port>...</port>
    <timeout></timeout>
    <notifyemailaddress>...</notifyemailaddress>
    <username></username>
    <password></password>
    <authentication_mechanism>PLAIN</authentication_mechanism>
    <fromaddress>...</fromaddress>
    <sslvalidate>disabled</sslvalidate>
  </smtp>
  ...
</notifications>
```

- `authentication_mechanism`: pfSense supports **PLAIN** and **LOGIN** only.
  There is **no OAuth2/XOAUTH2** support in the Notifications page.
- `notifyemailaddress` = recipient; `fromaddress` = sender.
- Edit via System → Advanced → Notifications (or the notification provider
  settings), not by hand-editing config.xml.

## Diagnosing a notification failure

Work through these in order:

1. **Read the config** — confirm server, port, auth mechanism, from/to.
2. **Test reachability from the firewall** — `ping`, then a port check.
3. **Distinguish the failure mode:**
   - **Host down** — ping fails.
   - **Host up, no SMTP service** — ping works but ports 25/587/465 are closed.
     This is *silent*: the connection times out rather than being refused.
   - **Firewall/routing** — host reachable but the port is filtered.
   - **Auth failure** — connects but rejects credentials (check mechanism and
     the from-address rules below).
4. **Check the log** — `grep -i "could not send\|smtp" /var/log/system.log`.

Test the relay from the firewall:

```bash
ping -c 2 <smtp-host>
echo "" | nc -w 3 <smtp-host> 25    # or 587 / 465
```

If `nc` returns an SMTP banner (e.g. `220 ...`), a service is listening. If it
hangs/times out while the host still pings, **nothing is listening on that port**
— the relay service is down or misconfigured, not a network/firewall problem.

## Microsoft 365 / Outlook SMTP authentication

**Basic auth (username/password, including app passwords) for Exchange Online
SMTP AUTH is being retired.** Timeline as published by Microsoft (early 2026 —
subject to change; verify current status before relying on it):

| Window | SMTP AUTH Basic auth |
| :--- | :--- |
| Now → Dec 2026 | Unchanged |
| End of Dec 2026 | **Disabled by default** for existing tenants (admins may re-enable) |
| New tenants after Dec 2026 | Unavailable by default; OAuth only |
| H2 2027 | Microsoft announces the final removal date |

**The pfSense constraint:** the Notifications page only speaks PLAIN/LOGIN
(Basic). It cannot do OAuth2. So even when a tenant allows Basic auth, pfSense can
only use it while Basic auth remains available.

### If you must use M365/Outlook (short-term)

- Prereqs: tenant SMTP AUTH enabled, MFA on the account, app passwords allowed.
- Server `smtp.office365.com`, port **587**, STARTTLS, mechanism PLAIN/LOGIN,
  username = the mailbox, password = app password.
- **From-address rule:** the sender must be the authenticated mailbox (or a
  send-as/delegated address). A mismatched `fromaddress` is rejected.

### Recommended: third-party relay

Because pfSense is Basic-auth-only and M365 Basic auth is sunsetting, the most
future-proof option is a third-party SMTP relay that supports PLAIN/LOGIN +
STARTTLS: SendGrid, Mailgun, Postmark, Amazon SES, Brevo. Point pfSense at the
provider's submission host/port 587 with the API key as username + password.

### Keep M365 as the sender (advanced)

Use an OAuth2 relay bridge (e.g. Postfix + `sasl-xoauth2`, or a Graph-based
relay) that authenticates to M365 via OAuth2 and presents a local SMTP endpoint
for pfSense. More moving parts; only worth it if M365 must remain the sender.

## Testing

After configuring, send a test and confirm delivery. If it fails, re-run the
diagnosis above — most issues are "no service listening" or a "from-address
mismatch", not bad credentials.
