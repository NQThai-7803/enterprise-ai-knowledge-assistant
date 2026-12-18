"""deploy/pilot/pilot_accounts.py (DEC-050): the new passwords are taken whole or not at all."""

import asyncio
from types import SimpleNamespace

import pytest

from deploy.pilot import pilot_accounts


def _environ(length: int) -> dict[str, str]:
    keys = [f"P{n:02d}" for n in range(1, 11)] + ["ADMIN"]
    return {f"PILOT_{key}_PASSWORD": "x" * length for key in keys}


def test_ten_pilot_and_the_admin_passwords_of_20_characters_are_taken() -> None:
    passwords = pilot_accounts.new_passwords(_environ(20))
    pilots = [f"p{n:02d}.pilot@example.test" for n in range(1, 11)]
    assert sorted(passwords) == ["admin.uat@example.test", *pilots]
    assert not set(passwords) & set(pilot_accounts.LOCKED_UAT)


@pytest.mark.parametrize(
    ("key", "length", "email"),
    [("P03", 0, r"p03\.pilot"), ("P03", 19, r"p03\.pilot"), ("ADMIN", 0, r"admin\.uat")],
)
def test_one_short_or_missing_password_refuses_them_all(key: str, length: int, email: str) -> None:
    environ = _environ(30)
    environ[f"PILOT_{key}_PASSWORD"] = "x" * length
    with pytest.raises(SystemExit, match=email):
        pilot_accounts.new_passwords(environ)


def _users(locked: set[int]) -> dict[str, SimpleNamespace]:
    return {
        f"p{n:02d}.pilot@example.test": SimpleNamespace(
            is_active=n not in locked, hashed_password=f"hash-{n}"
        )
        for n in range(1, 11)
    }


def test_unlock_activates_the_locked_pilot_accounts_and_keeps_their_passwords() -> None:
    users = _users(locked={2, 7})
    before = pilot_accounts.statuses(users)
    assert before[1] == "p02.pilot@example.test locked" and before[0].endswith(" active")
    assert pilot_accounts.unlock(users) == 2
    assert pilot_accounts.statuses(users) == [
        f"p{n:02d}.pilot@example.test active" for n in range(1, 11)
    ]
    assert [u.hashed_password for u in users.values()] == [f"hash-{n}" for n in range(1, 11)]


def test_unlock_twice_changes_nothing_the_second_time() -> None:
    users = _users(locked=set(range(1, 11)))
    assert pilot_accounts.unlock(users) == 10
    assert pilot_accounts.unlock(users) == 0
    assert all(u.is_active for u in users.values())


def test_a_status_line_holds_the_e_mail_and_the_state_only() -> None:
    for line in pilot_accounts.statuses(_users(locked={5})):
        email, state = line.split(" ")
        assert email.endswith(".pilot@example.test") and state in {"active", "locked"}


class _Session:
    def __init__(self, users: dict[str, SimpleNamespace]) -> None:
        self.users, self.commits = users, 0

    async def __aenter__(self) -> "_Session":
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None

    async def scalars(self, statement: object) -> list[SimpleNamespace]:
        return [SimpleNamespace(email=email, **vars(user)) for email, user in self.users.items()]

    async def commit(self) -> None:
        self.commits += 1


def test_run_unlock_prints_each_account_before_and_after_and_never_a_password(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    session = _Session(_users(locked={1, 10}))

    async def dispose() -> None:
        return None

    monkeypatch.setattr(pilot_accounts, "async_session_factory", lambda: session)
    monkeypatch.setattr(pilot_accounts, "dispose_database_engine", dispose)
    asyncio.run(pilot_accounts.run("unlock"))
    out = capsys.readouterr().out
    before, after = out.split("after:")
    assert "p01.pilot@example.test locked" in before and "p10.pilot@example.test locked" in before
    accounts = [line.strip() for line in after.splitlines() if ".pilot@" in line]
    assert accounts == [f"p{n:02d}.pilot@example.test active" for n in range(1, 11)]
    assert "unlock: 2 accounts unlocked, 8 already active" in out
    assert "hash-" not in out and session.commits == 1
