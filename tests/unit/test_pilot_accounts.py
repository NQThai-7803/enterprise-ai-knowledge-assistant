"""deploy/pilot/pilot_accounts.py (DEC-050): the new passwords are taken whole or not at all."""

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
