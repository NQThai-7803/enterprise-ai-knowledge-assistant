"""deploy/pilot/pilot_accounts.py (DEC-050): the new passwords are taken whole or not at all."""

import pytest

from deploy.pilot import pilot_accounts


def _environ(length: int) -> dict[str, str]:
    return {f"PILOT_P{n:02d}_PASSWORD": "x" * length for n in range(1, 11)}


def test_ten_passwords_of_20_characters_are_taken() -> None:
    passwords = pilot_accounts.new_passwords(_environ(20))
    assert sorted(passwords) == [f"p{n:02d}.pilot@example.test" for n in range(1, 11)]


@pytest.mark.parametrize("length", [0, 19])
def test_one_short_or_missing_password_refuses_them_all(length: int) -> None:
    environ = _environ(30)
    environ["PILOT_P03_PASSWORD"] = "x" * length
    with pytest.raises(SystemExit, match=r"p03\.pilot@example\.test"):
        pilot_accounts.new_passwords(environ)
