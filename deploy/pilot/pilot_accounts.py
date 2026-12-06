"""The 10 pilot accounts (DEC-050), in a one-off api container: pilot.ps1 rotate | lock.

  passwords  sets the password of each pNN.pilot@example.test from PILOT_PNN_PASSWORD (at least 20
             characters). There is no API to set another user's password, so this uses the app's
             session and hash_password, like app/scripts/seed_admin.py.
  lock       deactivates the 10 accounts (after the pilot); a login, a refresh and every request of
             an inactive account are refused.
Prints e-mails and counts only, never a password.
"""

from __future__ import annotations

import asyncio
import os
import sys

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import async_session_factory, dispose_database_engine
from app.models import User

ACCOUNTS = {f"P{n:02d}": f"p{n:02d}.pilot@example.test" for n in range(1, 11)}
MIN_LENGTH = 20


def new_passwords(environ: dict[str, str]) -> dict[str, str]:
    """The password of each e-mail, refused whole when one is missing or shorter than 20."""
    passwords = {email: environ.get(f"PILOT_{key}_PASSWORD", "") for key, email in ACCOUNTS.items()}
    short = sorted(email for email, password in passwords.items() if len(password) < MIN_LENGTH)
    if short:
        raise SystemExit(f"missing or shorter than {MIN_LENGTH} characters: {short}")
    return passwords


async def run(action: str) -> None:
    passwords = new_passwords(dict(os.environ)) if action == "passwords" else {}
    try:
        async with async_session_factory() as session:
            found = await session.scalars(select(User).where(User.email.in_(ACCOUNTS.values())))
            users = {user.email: user for user in found}
            missing = sorted(set(ACCOUNTS.values()) - set(users))
            if missing:
                raise SystemExit(f"not on this stack (run pilot.ps1 seed): {missing}")
            for email, user in users.items():
                if action == "passwords":
                    user.hashed_password = hash_password(passwords[email])
                else:
                    user.is_active = False
            await session.commit()
    finally:
        await dispose_database_engine()
    print(f"{action}: {len(users)} pilot accounts")


if __name__ == "__main__":
    if sys.argv[1:] not in (["passwords"], ["lock"]):
        raise SystemExit("usage: python deploy/pilot/pilot_accounts.py passwords|lock")
    asyncio.run(run(sys.argv[1]))
