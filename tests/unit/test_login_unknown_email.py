"""An unknown email at login verifies a password like a wrong password does (2026-11-29).

Not a timing test (it would be flaky): it checks that both branches call ``verify_password``, the
unknown one against a hash made with the same algorithm and parameters as stored ones.
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.core.exceptions import InvalidCredentialsError
from app.core.security import hash_password
from app.services import auth_service


def _login(
    monkeypatch: pytest.MonkeyPatch, user: object, record: AsyncMock | None = None
) -> list[tuple[str, str]]:
    calls: list[tuple[str, str]] = []

    def verify(password: str, hashed: str) -> bool:
        calls.append((password, hashed))
        return False

    monkeypatch.setattr(auth_service, "verify_password", verify)
    monkeypatch.setattr(auth_service.user_repository, "get_by_email", AsyncMock(return_value=user))
    service = auth_service.AuthService(SimpleNamespace(commit=AsyncMock()))
    monkeypatch.setattr(service, "_record_login_failure", record or AsyncMock())
    with pytest.raises(InvalidCredentialsError):
        asyncio.run(service.login(email="someone@example.test", password="not-it"))
    service._record_login_failure.assert_awaited_once()
    return calls


def test_a_wrong_password_and_an_unknown_email_both_verify(monkeypatch: pytest.MonkeyPatch) -> None:
    stored = hash_password("the-right-one")
    known = _login(monkeypatch, SimpleNamespace(id=uuid4(), hashed_password=stored, is_active=True))
    unknown = _login(monkeypatch, None)

    assert known == [("not-it", stored)]
    assert len(unknown) == 1 and unknown[0][0] == "not-it"
    assert unknown[0][1] == auth_service.unknown_email_password_hash()


def test_a_failed_login_names_the_account_only_when_it_exists(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """DEC-050: failed logins count per account; an unknown address is never stored."""
    known, unknown = AsyncMock(), AsyncMock()
    user = SimpleNamespace(id=uuid4(), hashed_password=hash_password("x"), is_active=True)
    _login(monkeypatch, user, known)
    _login(monkeypatch, None, unknown)

    assert known.await_args.kwargs["user_id"] == user.id
    assert "user_id" not in unknown.await_args.kwargs


def test_the_unknown_email_hash_is_made_like_a_stored_one() -> None:
    dummy = auth_service.unknown_email_password_hash()
    stored = hash_password("any password")

    # "$argon2id$v=19$m=...,t=...,p=...$salt$hash": the same scheme, version and cost parameters.
    assert dummy.split("$")[1:4] == stored.split("$")[1:4]
    assert auth_service.unknown_email_password_hash() == dummy  # made once
