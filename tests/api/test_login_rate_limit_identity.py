"""Login rate limits per client address and account (TASKS [Cao], 2026-12-03).

Behind one proxy every user shares its address, so counting per address alone let one person's
wrong passwords lock everyone out. The client address is uvicorn's: X-Forwarded-For counts only
from a peer in FORWARDED_ALLOW_IPS, and then its right-most untrusted entry.
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.core.config import Settings
from app.core.exceptions import ApplicationError, application_error_handler
from app.core.rate_limit import (
    InMemoryFixedWindowRateLimiter,
    enforce_rate_limit,
    login_identity,
    login_rule,
)


def login_client(peer: str, *, forwarded_allow_ips: str = "127.0.0.1") -> TestClient:
    """A login route under uvicorn's proxy-header handling, 5 logins / 60 s."""
    settings = Settings(_env_file=None, rate_limit_enabled=True, rate_limit_login_requests=5)
    limiter = InMemoryFixedWindowRateLimiter()
    app = FastAPI()
    app.add_exception_handler(ApplicationError, application_error_handler)

    @app.post("/login/{email}")
    async def login(email: str, request: Request) -> dict[str, str]:
        await enforce_rate_limit(
            request,
            rule=login_rule(settings),
            identity=login_identity(request, email),
            limiter=limiter,
            settings=settings,
        )
        return {"status": "ok"}

    proxied = ProxyHeadersMiddleware(app, trusted_hosts=forwarded_allow_ips)
    return TestClient(proxied, client=(peer, 50000))


def attempts(client: TestClient, email: str, forwarded: list[str | None]) -> list[int]:
    return [
        client.post(f"/login/{email}", headers={"X-Forwarded-For": f} if f else {}).status_code
        for f in forwarded
    ]


def test_five_wrong_logins_for_one_email_do_not_block_another_on_the_same_address() -> None:
    client = login_client("203.0.113.7")

    assert attempts(client, "a@example.test", [None] * 6) == [200] * 5 + [429]
    assert attempts(client, "b@example.test", [None]) == [200]


def test_a_forged_forwarded_for_from_an_untrusted_peer_is_ignored() -> None:
    client = login_client("203.0.113.7", forwarded_allow_ips="10.0.0.0/8")
    forged = [f"198.51.100.{i}" for i in range(6)]

    assert attempts(client, "a@example.test", forged) == [200] * 5 + [429]


def test_behind_a_trusted_proxy_only_the_address_it_appended_counts() -> None:
    client = login_client("10.1.2.3", forwarded_allow_ips="10.0.0.0/8")
    # The client forges the left part; the proxy appends the real address.
    forged = [f"198.51.100.{i}, 203.0.113.7" for i in range(6)]

    assert attempts(client, "a@example.test", forged) == [200] * 5 + [429]
    assert attempts(client, "a@example.test", ["203.0.113.8"]) == [200]  # another client


def test_the_identity_hashes_the_email() -> None:
    request = Request({"type": "http", "headers": [], "client": ("203.0.113.7", 1)})

    identity = login_identity(request, "Someone@Example.test")

    assert identity.startswith("ip:203.0.113.7|email:")
    assert "someone" not in identity.lower()
    assert identity == login_identity(request, " someone@example.test ")
