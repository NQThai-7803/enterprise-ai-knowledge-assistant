# Pilot 2026-12-17 to 23: access from other machines (proposal, DEC-048 item 5)

**Status:** the owner chose **Tailscale Funnel** on 2026-12-04 (DEC-050), section below. The stack itself still listens on 127.0.0.1:18480 only; Funnel is opened by the owner before each session and closed after.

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

## Chosen: Tailscale Funnel (DEC-050)

Funnel is not option B1: B1 keeps the pilot inside the tailnet, Funnel publishes it on the internet at `https://eaka.<tailnet>.ts.net`. This is intended: the 10 testers do not install Tailscale (owner, 2026-12-07).

**How it runs:**

- The owner runs `deploy\pilot\pilot-open.ps1` as Administrator before a session: `tailscale funnel --bg --yes 18480`, a warning "Funnel đang mở ra internet" with the opening time, then `tailscale funnel status`.
  - It refuses when the stack does not answer the machine's Funnel name yet, so a tester never meets nginx's 444 or the API's host check.
  - `deploy\pilot\pilot-close.ps1` (Administrator) turns HTTPS 443 off after the session, prints the status and fails unless it is empty.
- **Name:** `deploy\pilot\pilot.ps1 host -Name <name>` writes `FRONTEND_SERVER_NAMES=<name>` and `TRUSTED_HOSTS=localhost,127.0.0.1,<name>` into the pilot clone's `.env`, never into the repository (it is public). `pilot.ps1 up` applies it; it recreates api and frontend, so only before 2026-12-17.
- **Port:** unchanged, `127.0.0.1:18480`. Funnel connects from the laptop itself: no LAN exposure, no firewall rule.
- **Tailnet:** Funnel and HTTPS certificates must be enabled for the machine `eaka` (the `funnel` node attribute).
- **Check while Funnel is open:** `deploy\pilot\pilot.ps1 check -Base https://<name> -Matrix <corpus v3 dev yaml>`, from a container on the laptop through the public name:
  - nginx answers the name (no 444);
  - the 10 accounts log in, see only their documents and answer the matrix;
  - an answer whose stream is closed after `stream.started` still ends in `message.completed`;
  - the 6th wrong login is 429 and another account still logs in;
  - no cookie without Secure (the stack sets none: the token stays in the browser's memory);
  - `manager.uat` and `staff.uat` are locked (403) and `admin.uat` refuses its demo password (401).

**Risks:**

- **Public:** while Funnel is open, anyone who has the name reaches the login page.
  - The name is not secret: the certificate for it is published in Certificate Transparency logs.
  - Seen on the first opening (2026-12-07): crawlers and unknown browsers loaded the page within minutes.
    - Since then nginx serves `/robots.txt` with `Disallow: /` and sends `X-Robots-Tag: noindex, nofollow`. Well-behaved crawlers stop; others do not.
    - Every request is logged with its user agent and client address in `PILOT_LOG_DIR`, and `pilot.ps1 report` sums the ones without a token ("unusual access").
  - Mitigations:
    - open only during sessions;
    - passwords of 30 random characters (`pilot.ps1 rotate`);
    - the 10 accounts locked after 2026-12-23 (`pilot.ps1 lock`).
- **Other accounts on the stack:** the UAT seed also creates `admin.uat` (ADMIN), `manager.uat` and `staff.uat`, with the demo's passwords, and gives them back at every `up`.
  - On the pilot (owner, 2026-12-07): `manager.uat` and `staff.uat` are locked; `admin.uat` stays active with its own random password of 30 characters, in the same file as the 10 pilot passwords.
  - `pilot.ps1 up` sets them again right after the seed (`pilot_accounts.py apply`); `check` fails if the demo passwords work again.
- **TLS:** it ends on the laptop (tailscaled holds the certificate). Tailscale's relays carry the encrypted stream only. Inside the laptop it is plain HTTP to nginx.
- **One client address:** every request reaches nginx from tailscaled on the laptop.
  - **Login:** the 5 per 60 s limit counts per account only. Wrong passwords typed for one account from anywhere lock that account for 60 s.
  - **Refresh:** `/auth/refresh` is limited per address (`RATE_LIMIT_REFRESH_REQUESTS`, 10 per 60 s by default), so all testers share it.
    - Access tokens last 15 minutes. Ten testers who log in within the same minute all refresh within the same minute 15 minutes later: exactly the default limit.
    - The pilot clone's `.env` sets `RATE_LIMIT_REFRESH_REQUESTS=60` (owner, 2026-12-07). Counting per user or token instead is in `TASKS.md`.
- **Availability:** the pilot stops when the laptop sleeps, loses its internet link or Tailscale stops.

## Recommendation

- **Testers in the office, on a network the company controls:** option A. It is the smallest change, but it has no encryption.
- **Testers elsewhere, or a shared Wi-Fi:** B1, if the testers can install a client; otherwise B2.
- **Whichever is chosen:**
  - it is added after the owner's choice, as an overlay of the pilot clone;
  - it is checked with `deploy/pilot/pilot.ps1 check` from another machine;
  - it is closed after 2026-12-23.
