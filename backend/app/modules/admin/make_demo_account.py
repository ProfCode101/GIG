"""Create (or reset) a ready-to-use demo account for presentations.

The account is already identity-verified and is both a client and a gig worker, so it can show every
feature without going through the NID upload and face check. Run it once on each database:

    docker exec gig_backend python -m app.modules.admin.make_demo_account --password "Choose-a-password-1"

Optional: --email demo.user@example.com  --name "Demo User"
The password is never stored in the code: you choose it when you run this.
Running it again resets the account (verified, active, new password).
"""

import secrets
import sys
from datetime import datetime, timezone

from app import models as _models  # noqa: F401  (register every model)
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.modules.admin.dependencies import is_admin_email
from app.modules.profiles.models import ClientProfile, GigWorkerProfile
from app.modules.users.models import User


def _option(argv: list[str], name: str, default: str | None = None) -> str | None:
    if name in argv and argv.index(name) + 1 < len(argv):
        return argv[argv.index(name) + 1]
    return default


def main(argv: list[str]) -> int:
    password = _option(argv, "--password")
    email = (_option(argv, "--email", "demo.user@example.com") or "").strip().lower()
    name = _option(argv, "--name", "Demo User")
    if not password or len(password) < 8:
        print(__doc__)
        print("Give a --password with at least 8 characters.")
        return 2
    if is_admin_email(email):
        print("The demo account can't use an admin email.")
        return 2

    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        user = db.query(User).filter(User.email == email).one_or_none()
        if user is None:
            while True:
                phone = f"+88019{secrets.randbelow(10**8):08d}"
                if not db.query(User.id).filter(User.mobile_e164 == phone).first():
                    break
            user = User(full_name=name, email=email, mobile_e164=phone)
            db.add(user)
        user.password_hash = hash_password(password)
        user.password_updated_at = now
        user.email_verified_at = user.email_verified_at or now
        if user.status != "suspended":  # an admin's suspension survives a restart (Feature 3)
            user.status = "active"
        user.failed_login_attempts = 0
        user.locked_until = None
        user.verification_status = "verified"
        user.verified_at = user.verified_at or now
        db.flush()
        for profile in (ClientProfile, GigWorkerProfile):
            if db.get(profile, user.id) is None:
                db.add(profile(user_id=user.id))
        db.commit()

    print(f"Demo account ready (verified, client + gig worker).\n  Email:    {email}\n  Password: {password}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
