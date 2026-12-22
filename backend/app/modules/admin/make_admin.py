"""Create or remove admin accounts. Admins can't sign up on the website.

Run inside the backend container:

  Admins can also sign up themselves at /auth/admin-register with the team's ADMIN_SIGNUP_CODE.

  Create an admin (gets the email firstname.lastname@admin.gig.com):
    docker exec gig_backend python -m app.modules.admin.make_admin create "Rabeya Bashar" --password "Choose-a-password-1"
    (without --password a random one is printed; add --phone 017XXXXXXXX to set their mobile number)

  Remove admin rights:
    docker exec gig_backend python -m app.modules.admin.make_admin remove rabeya.bashar@admin.gig.com
"""

import re
import secrets
import sys

from app import models as _models  # noqa: F401  (register every model)
from app.core.database import SessionLocal
from app.modules.admin.accounts import create_admin, placeholder_phone
from app.modules.admin.dependencies import ADMIN_EMAIL_DOMAIN, is_admin_email
from app.modules.users.models import StaffRole, User

MOBILE = re.compile(r"^\+8801[3-9][0-9]{8}$")


def _option(argv: list[str], name: str) -> str | None:
    if name in argv:
        index = argv.index(name)
        if index + 1 < len(argv):
            return argv[index + 1]
    return None


def _email_for(db, full_name: str) -> str:
    base = ".".join(re.findall(r"[a-z0-9]+", full_name.lower())) or "admin"
    email, number = f"{base}@{ADMIN_EMAIL_DOMAIN}", 1
    while db.query(User.id).filter(User.email == email).first():
        number += 1
        email = f"{base}{number}@{ADMIN_EMAIL_DOMAIN}"
    return email


def _phone(db, given: str | None) -> str:
    if given:
        digits = re.sub(r"\D", "", given).removeprefix("880").removeprefix("0")
        phone = "+880" + digits
        if not MOBILE.match(phone):
            raise SystemExit(f"{given} is not a Bangladeshi mobile number like 01712345678")
        return phone
    return placeholder_phone(db)  # never shown to members


def create(argv: list[str]) -> int:
    names = [arg for arg in argv if not arg.startswith("--") and arg not in {_option(argv, "--password"), _option(argv, "--phone")}]
    if len(names) != 1 or not names[0].strip():
        print(__doc__)
        return 2
    full_name = " ".join(names[0].split())
    password = _option(argv, "--password") or secrets.token_urlsafe(12)
    if len(password) < 8:
        print("The password must have at least 8 characters.")
        return 2

    with SessionLocal() as db:
        email = _email_for(db, full_name)
        create_admin(db, full_name, email, password, _phone(db, _option(argv, "--phone")))

    print(f"Admin account created.\n  Email:    {email}\n  Password: {password}")
    return 0


def remove(argv: list[str]) -> int:
    if len(argv) != 1 or not is_admin_email(argv[0]):
        print(f"Give the admin's email, ending in @{ADMIN_EMAIL_DOMAIN}.")
        return 2
    with SessionLocal() as db:
        user = db.query(User).filter(User.email == argv[0].strip().lower()).one_or_none()
        role = db.get(StaffRole, user.id) if user else None
        if role is not None:
            db.delete(role)
            user.status = "deactivated"  # the account only existed to be an admin
            db.commit()
    print(f"{argv[0]} is no longer an admin and can't sign in.")
    return 0


def main(argv: list[str]) -> int:
    if argv[:1] == ["create"]:
        return create(argv[1:])
    if argv[:1] == ["remove"]:
        return remove(argv[1:])
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
