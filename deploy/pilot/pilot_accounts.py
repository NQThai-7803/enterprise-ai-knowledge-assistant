"""The pilot's accounts (DEC-050), in a one-off api container: pilot.ps1 rotate | up | lock |
unlock.

  apply  sets the password of each pNN.pilot@example.test from PILOT_PNN_PASSWORD and of
         admin.uat from PILOT_ADMIN_PASSWORD (at least 20 characters each), and deactivates
         manager.uat and staff.uat. The UAT seed of every `up` gives those three their demo
         password back and reactivates them, so pilot.ps1 up runs this right after it.
         There is no API to set another user's password: this uses the app's session and
         hash_password, like app/scripts/seed_admin.py.
  lock   deactivates the 10 pilot accounts (after the pilot); a login, a refresh and every
         request of an inactive account are refused.
  unlock activates the 10 pilot accounts again (T13: the smoke test logs them in); their
         passwords stay. Prints each one's e-mail and active or locked, before and after.
Prints counts, e-mails and active or locked only, never a password.
"""

from __future__ import annotations

import asyncio
import os
import sys
from collections.abc import Mapping
from typing import Any

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import async_session_factory, dispose_database_engine
from app.models import User

ACCOUNTS = {f"P{n:02d}": f"p{n:02d}.pilot@example.test" for n in range(1, 11)}
# Behind Funnel the stack is on the internet: admin.uat gets its own password, the UAT manager
# and staff accounts are not used by the pilot (DEC-050).
PASSWORDS = {**ACCOUNTS, "ADMIN": "admin.uat@example.test"}
LOCKED_UAT = ("manager.uat@example.test", "staff.uat@example.test")
MIN_LENGTH = 20


def new_passwords(environ: dict[str, str]) -> dict[str, str]:
    """The password of each e-mail, refused whole when one is missing or shorter than 20."""
    passwords = {
        email: environ.get(f"PILOT_{key}_PASSWORD", "") for key, email in PASSWORDS.items()
    }
    short = sorted(email for email, password in passwords.items() if len(password) < MIN_LENGTH)
    if short:
        raise SystemExit(f"missing or shorter than {MIN_LENGTH} characters: {short}")
    return passwords


def statuses(users: Mapping[str, Any]) -> list[str]:
    """One line per pilot account: its e-mail, then active or locked."""
    return [
        f"{email} {'active' if users[email].is_active else 'locked'}" for email in ACCOUNTS.values()
    ]


def unlock(users: Mapping[str, Any]) -> int:
    """Activates every pilot account that is locked; how many were (0 when none: idempotent)."""
    locked = [users[email] for email in ACCOUNTS.values() if not users[email].is_active]
    for user in locked:
        user.is_active = True
    return len(locked)


async def run(action: str) -> None:
    passwords = new_passwords(dict(os.environ)) if action == "apply" else {}
    # apply: 11 passwords, then 2 locks; lock and unlock: the 10 pilot accounts.
    emails = [*passwords, *LOCKED_UAT] if action == "apply" else list(ACCOUNTS.values())
    try:
        async with async_session_factory() as session:
            found = await session.scalars(select(User).where(User.email.in_(emails)))
            users = {user.email: user for user in found}
            missing = sorted(set(emails) - set(users))
            if missing:
                raise SystemExit(f"not on this stack (run pilot.ps1 seed): {missing}")
            if action == "unlock":
                print("before:", *statuses(users), sep="\n  ")
                unlocked = unlock(users)
                await session.commit()
                print("after:", *statuses(users), sep="\n  ")
                active = len(users) - unlocked
                print(f"unlock: {unlocked} accounts unlocked, {active} already active")
                return
            for email, user in users.items():
                if email in passwords:
                    user.hashed_password = hash_password(passwords[email])
                else:
                    user.is_active = False
            await session.commit()
    finally:
        await dispose_database_engine()
    print(
        f"{action}: {len(passwords)} passwords set, {len(users) - len(passwords)} accounts locked"
    )


if __name__ == "__main__":
    if sys.argv[1:] not in (["apply"], ["lock"], ["unlock"]):
        raise SystemExit("usage: python deploy/pilot/pilot_accounts.py apply|lock|unlock")
    asyncio.run(run(sys.argv[1]))
