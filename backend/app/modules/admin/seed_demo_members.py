"""Demo members for showing the admin verification review (e.g. to faculty) without cameras or real IDs.

Creates 10 members with fake "SAMPLE - TEST ONLY" ID photos and selfies, in different situations:
documents waiting for review (faces matching, not matching, borderline) and members with no documents.

    docker exec gig_backend python -m app.modules.admin.seed_demo_members --password "Choose-a-password-1"

Run it again with --reset to put everyone back to their starting state (e.g. after a demo where you
approved and rejected some of them). The password is never stored in the code: you choose it here.
"""

import io
import sys
from datetime import date, datetime, timezone
from uuid import uuid4

from PIL import Image, ImageDraw

from app import models as _models  # noqa: F401  (register every model)
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.modules.admin.accounts import placeholder_phone
from app.modules.profiles.models import ClientProfile, GigWorkerProfile
from app.modules.users.models import User
from app.modules.verification import review, service
from app.modules.verification.schema import ConfirmNidInput

# name, email, role, NID number, face match score (None = hasn't uploaded documents yet)
MEMBERS = [
    ("Nadia Rahman", "nadia.worker@example.com", "worker", "1990123456", 0.82),
    ("Karim Hossain", "karim.client@example.com", "client", "2001987654", 0.21),
    ("Sumi Akter", "sumi.new@example.com", "worker", None, None),
    ("Tanvir Ahmed", "tanvir.worker@example.com", "worker", "1985456789", 0.91),
    ("Farhana Islam", "farhana.client@example.com", "client", "1993234567", 0.77),
    ("Rafiq Uddin", "rafiq.worker@example.com", "worker", "1979345678", 0.41),
    ("Mitu Chowdhury", "mitu.client@example.com", "client", "1996567890", 0.18),
    ("Jannat Ara", "jannat.client@example.com", "client", "2000678901", 0.86),
    ("Imran Kabir", "imran.worker@example.com", "worker", "1988789012", 0.30),
    ("Arif Hasan", "arif.new@example.com", "worker", None, None),
]

SKIN = [(198, 160, 128), (176, 134, 102), (150, 110, 82), (205, 170, 140)]


def _png(draw_fn, size, background) -> bytes:
    image = Image.new("RGB", size, background)
    draw_fn(ImageDraw.Draw(image), image.size)
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def fake_id(name: str, number: str, tone) -> bytes:
    def draw(d, size):
        w, h = size
        d.rectangle([0, 0, w, 60], fill=(18, 104, 79))
        d.text((20, 22), "SAMPLE NATIONAL ID CARD - TEST ONLY", fill="white")
        d.ellipse([40, 100, 190, 260], fill=tone)
        d.rectangle([40, 270, 190, 340], fill=(60, 60, 80))
        for i, line in enumerate([f"Name: {name}", "Date of Birth: 01 Jan 1999", f"NID No: {number}"]):
            d.text((230, 120 + i * 40), line, fill=(20, 20, 20))
        d.text((230, 330), "NOT A REAL DOCUMENT", fill=(180, 30, 30))
    return _png(draw, (640, 400), (236, 244, 240))


def fake_selfie(tone) -> bytes:
    def draw(d, size):
        w, h = size
        d.ellipse([w / 2 - 90, 60, w / 2 + 90, 280], fill=tone)
        d.rectangle([w / 2 - 140, 290, w / 2 + 140, h], fill=(60, 60, 80))
        d.text((20, 20), "SAMPLE SELFIE - TEST ONLY", fill=(20, 20, 20))
    return _png(draw, (480, 480), (220, 228, 236))


def main(argv: list[str]) -> int:
    password = argv[argv.index("--password") + 1] if "--password" in argv and argv.index("--password") + 1 < len(argv) else None
    if not password or len(password) < 8:
        print(__doc__)
        print("Give a --password with at least 8 characters.")
        return 2
    reset = "--reset" in argv
    now = datetime.now(timezone.utc)

    with SessionLocal() as db:
        for index, (name, email, role, number, score) in enumerate(MEMBERS):
            user = db.query(User).filter(User.email == email).one_or_none()
            if user is None:
                user = User(full_name=name, email=email, mobile_e164=placeholder_phone(db, "+88017"))
                db.add(user)
            user.password_hash = hash_password(password)
            user.password_updated_at = now
            user.email_verified_at = user.email_verified_at or now
            if user.status != "suspended":  # an admin's suspension survives a restart (Feature 3)
                user.status = "active"
            user.failed_login_attempts = 0
            user.locked_until = None
            db.flush()
            profile = ClientProfile if role == "client" else GigWorkerProfile
            if db.get(profile, user.id) is None:
                db.add(profile(user_id=user.id))
            if reset and user.verification_status in ("verified", "rejected"):
                user.verification_status, user.verified_at = "not_submitted", None
            db.commit()

            if number is None or user.verification_status != "not_submitted":
                continue  # no documents for this member, or already submitted (use --reset to start over)
            tone = SKIN[index % len(SKIN)]
            selfie_tone = tone if score >= service.FACE_THRESHOLD else tuple(max(c - 70, 0) for c in tone)
            submission_id = uuid4()
            service.save_confirmed_nid(db, user.id, ConfirmNidInput(
                submission_id=submission_id, nid_number=number, full_name=name, date_of_birth=date(1999, 1, 1),
            ))
            review.stage_document(user.id, submission_id, fake_id(name, number, tone))
            review.stage_selfie(user.id, submission_id, fake_selfie(selfie_tone), score >= service.FACE_THRESHOLD, score)
            review.submit_for_review(db, user.id, submission_id)

        print(f"{len(MEMBERS)} demo members ready. Password for all: {password}")
        for name, email, _role, number, score in MEMBERS:
            situation = "no documents yet" if number is None else f"waiting for review, face match {round(score * 100)}%"
            print(f"  {email:<30} {name:<16} {situation}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
