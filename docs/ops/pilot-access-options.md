# Pilot 2026-12-17 to 23: access from other machines (proposal, DEC-048 item 5)

**Status:** for the owner to choose. Until then the pilot stack listens on 127.0.0.1:18480 only, as the demo does.

**What stays the same in both options:**

- The browser reaches only the frontend's nginx. It serves the app and proxies `/api/` and `/health/` to the API on the same origin, so no CORS change is needed.
- Login gives a bearer token kept in memory, with no cookie. Plain HTTP therefore works, but the token and the password cross the network in clear unless the path is encrypted.
- nginx answers 444 to any Host not in `server_name` (TC-SEC-08). The API refuses any Host not in `TRUSTED_HOSTS`. Both must list the name the testers type.
- The login limit counts per client address + account, 5 per 60 s. The address is the one nginx sees (`X-Forwarded-For $remote_addr`).

## Option A: the laptop's LAN address

**Changes:**

| Where | Today | Pilot |
|---|---|---|
| frontend port (`deploy/demo/compose.demo.yaml`, through a pilot overlay) | `127.0.0.1:18480:8080` | `<LAN IP>:18480:8080`: the LAN address only, never `0.0.0.0` |
| `FRONTEND_SERVER_NAMES` (frontend environment) | empty | `<LAN IP>` |
| `TRUSTED_HOSTS` (`.env` of the pilot clone) | `localhost,127.0.0.1` | `localhost,127.0.0.1,<LAN IP>` |
| Windows Defender Firewall | none | inbound TCP 18480, Private profile only, remote address `LocalSubnet` |
| Laptop | | a fixed address (DHCP reservation); no sleep for the week |

**Risks:**

- **No TLS:** passwords, tokens, questions and answers are readable by anyone who can capture traffic on that network segment (shared Wi-Fi, ARP spoofing).
  - Acceptable only on a network the company controls (wired, or WPA2/3-Enterprise), never guest or public Wi-Fi.
  - TLS would need a certificate the 10 browsers trust. It is not proposed for one week.
- **Reach:** every device on the subnet reaches the login page. The 5 per 60 s limit per address + account slows guessing; the shared per-IP ceiling is still in Later.
- **Docker Desktop on Windows:** publishing a port can add its own firewall allow rule. After the change, check from another machine that 18480 answers and that no other port of the stack does.
- **Availability:** the pilot stops when the laptop sleeps, changes network or reboots. Do not recreate the `api` container: the 403/404 counts of `pilot_report.py` come from its log.

## Option B: a tunnel

**B1, Tailscale (a private network, not Funnel):**

- Each tester installs Tailscale and joins the owner's tailnet. They reach `http://<laptop's tailnet name>:18480`.
- **Changes:**
  - the port is bound to the laptop's tailnet address instead of the LAN one;
  - `FRONTEND_SERVER_NAMES` and `TRUSTED_HOSTS` take the tailnet name (MagicDNS) and/or its 100.x address;
  - a tailnet ACL allows only TCP 18480 of the laptop to the testers.
- **Risks:**
  - Traffic is encrypted end to end (WireGuard); the coordination service sees device metadata, not content.
  - Without the ACL, tailnet members reach every port of the laptop.
  - Needs a client install on 10 machines, which company devices may block. The tailnet account becomes an access path that must be closed after the pilot.

**B2, Cloudflare Tunnel with Cloudflare Access:**

- A `cloudflared` container on the stack network forwards `https://<pilot host>` to `http://frontend:8080`. Access lets only the 10 testers' e-mails through (one-time code) before the app.
- **Changes:**
  - a domain on Cloudflare, a tunnel and an Access policy;
  - `FRONTEND_SERVER_NAMES` and `TRUSTED_HOSTS` take the pilot host name;
  - no inbound port on the laptop.
- **Risks:**
  - Cloudflare terminates TLS: it can see passwords, tokens, questions, answers and the excerpts of corpus v3. That is third-party processing of the pilot's data.
  - The host name is public. If the Access policy is missing or wrong, the login page is open to the internet. The quick `trycloudflare.com` URL has no Access gate and must not be used.
  - nginx sees every request as coming from `cloudflared`. The login limit then works per account only: wrong passwords typed for one account from anywhere lock that account for 60 s.
  - Depends on the provider and the laptop's internet link.

## Recommendation

- **Testers in the office, on a network the company controls:** option A. It is the smallest change, but it has no encryption.
- **Testers elsewhere, or a shared Wi-Fi:** B1, if the testers can install a client; otherwise B2.
- **Whichever is chosen:**
  - it is added after the owner's choice, as an overlay of the pilot clone;
  - it is checked with `deploy/pilot/pilot.ps1 check` from another machine;
  - it is closed after 2026-12-23.
