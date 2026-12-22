"""Demo data for the worker dashboard, so demo.user@example.com has something to show as a worker.

Adds funded jobs from the demo clients Sadia and Rahim that the demo user applied to:

    Brand identity for an organic tea shop   Sadia hired the demo user, work in progress
    Packaging design for a spice shop        waiting for an answer
    Bangla subtitles for a short video       waiting for an answer
    Social media posts for a tea stall       waiting for an answer
    Menu translation for a restaurant        Sadia hired Nusrat instead, so "not selected"

The jobs are funded with sandbox money (the same bookkeeping as the hiring demo) and the hiring and
starting go through the payments module's own escrow.hire() and escrow.start(). Each job is made once;
running again adds nothing.

    docker exec gig_backend python -m app.modules.my_dashboard.seed_demo_worker --password "..."

Run after seed_demo_history (which creates Sadia, Rahim and Nusrat). The startup does this order.
"""

import sys
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import text

from app import models as _models  # noqa: F401  (register every model)
from app.core.database import SessionLocal
from app.modules.applicants.seed_demo_applicants import _fund
from app.modules.jobs.models import Job
from app.modules.payments import escrow
from app.modules.public_profiles.seed_demo_history import DEMO_EMAIL
from app.modules.users.models import User

DEMO_MARK = "Demo job for the worker dashboard."
NUSRAT = "nusrat.worker@example.com"

# client, title, category, budget (taka), demo user's bid (taka), delivery days, what happens, message
JOBS = [
    ("sadia.client@example.com", "Brand identity for an organic tea shop", "Design", 4000, 3500, 10, "working",
     "I'd love to build this. Logo, colours and a small style guide for your packets and signboard."),
    ("rahim.client@example.com", "Packaging design for a spice shop", "Design", 2000, 1800, 7, "pending",
     "I can design clean, readable labels for each spice and prepare the print files."),
    ("sadia.client@example.com", "Bangla subtitles for a short video", "Writing & Translation", 1500, 1400, 5,
     "pending", "I translate Bangla and English every day and can time the subtitles too."),
    ("rahim.client@example.com", "Social media posts for a tea stall", "Design", 1000, 900, 4, "pending",
     "Eight bright post designs with your prices, ready for Facebook and Instagram."),
    ("sadia.client@example.com", "Menu translation for a restaurant", "Writing & Translation", 1200, 1100, 3,
     "not_selected", "I translated a café menu last month and can finish this in three days."),
]


def _option(argv: list[str], name: str) -> str | None:
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else None


def _apply(db, job: Job, worker: User, bid_taka: int, days: int, message: str, at: datetime) -> UUID:
    db.execute(text("insert into gig.gig_worker_profiles (user_id) values (:id) on conflict do nothing"),
               {"id": worker.id})
    return UUID(str(db.execute(
        text("""insert into gig.proposals (job_id, client_user_id, job_budget_poisha, worker_user_id,
                                           cover_letter, bid_poisha, delivery_value, delivery_unit, created_at)
                values (:job, :client, :budget, :worker, :message, :bid, :days, 'days', :at) returning id"""),
        {"job": job.id, "client": job.client_user_id, "budget": job.budget_poisha, "worker": worker.id,
         "message": message, "bid": bid_taka * 100, "days": days, "at": at},
    ).scalar_one()))


def main(argv: list[str]) -> int:
    password = _option(argv, "--password")
    if not password or len(password) < 8:
        print(__doc__)
        print("Give a --password with at least 8 characters.")
        return 2

    now = datetime.now(timezone.utc)
    made = 0
    with SessionLocal() as db:
        emails = {DEMO_EMAIL, NUSRAT, *(j[0] for j in JOBS)}
        people = {u.email: u for u in db.query(User).filter(User.email.in_(emails)).all()}
        if len(people) < len(emails):
            print("Run make_demo_account and seed_demo_history first.")
            return 1
        demo = people[DEMO_EMAIL]

        for order, (client_email, title, category, budget, bid, days, outcome, message) in enumerate(JOBS):
            client = people[client_email]
            exists = db.execute(
                text("select 1 from gig.jobs where client_user_id = :id and title = :title and description = :mark"),
                {"id": client.id, "title": title, "mark": DEMO_MARK},
            ).first()
            if exists:
                continue

            posted = now - timedelta(days=3, hours=order)
            escrow.actor(db, "client", client.id)
            job = Job(client_user_id=client.id, title=title, description=DEMO_MARK, budget_poisha=budget * 100,
                      category_id=db.execute(text("select id from gig.categories where name_en = :name"),
                                             {"name": category}).scalar_one(),
                      duration_value=days, duration_unit="days", deadline_at=now + timedelta(days=5),
                      hire_by_at=now + timedelta(days=7), unpaid_expires_at=now + timedelta(days=1), is_remote=True,
                      moderation_status="good", moderation_state="completed", moderation_checked_at=posted,
                      created_at=posted)
            db.add(job)
            db.flush()
            _fund(db, job, client, posted)
            mine = _apply(db, job, demo, bid, days, message, posted + timedelta(hours=5))

            if outcome == "working":
                escrow.hire(db, client.id, job.id, mine)  # commits
                escrow.start(db, demo.id, job.id)  # commits
            elif outcome == "not_selected":
                nusrat = _apply(db, job, people[NUSRAT], bid - 100, days, "Happy to help with this menu.",
                                posted + timedelta(hours=6))
                escrow.hire(db, client.id, job.id, nusrat)  # commits, and marks the demo user's application
            db.commit()
            made += 1
    print(f"Worker dashboard demo ready ({made} new jobs).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
