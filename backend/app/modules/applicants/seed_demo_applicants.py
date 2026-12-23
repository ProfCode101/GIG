"""A funded demo job with applicants, so "view applicants and hire" can be shown without paying.

Makes sure demo.user@example.com always has OPEN_JOBS open, funded jobs, each with four applicants:

    Nusrat Jahan   nusrat.worker@example.com   5.0 stars, one finished task
    Tahmid Hasan   tahmid.worker@example.com   4.5 stars, two finished tasks
    Lamia Sultana  lamia.worker@example.com    new on GIG, no reviews yet
    Nadia Rahman   nadia.worker@example.com    still waiting for admin verification, so she can't be hired

The job is funded with sandbox money written straight into the ledger (no shurjoPay, no real money),
the same bookkeeping the payments module does after a successful payment. After you hire someone in a
demo, the next run (every backend start) tops the open jobs back up, so the demo can be repeated.

    docker exec gig_backend python -m app.modules.applicants.seed_demo_applicants --password "..."

Run after make_demo_account, seed_demo_members and seed_demo_history (the startup does this order).
"""

import sys
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import select, text

from app import models as _models  # noqa: F401  (register every model)
from app.core.database import SessionLocal
from app.modules.jobs.models import Job
from app.modules.payments import escrow
from app.modules.payments.models import Escrow, Payment, Receipt
from app.modules.payments.service import account, transfer
from app.modules.platform.models import PlatformSetting
from app.modules.public_profiles.seed_demo_history import DEMO_EMAIL, _finished_task, _partner
from app.modules.users.models import User

DEMO_MARK = "Demo job for the hiring demo."

NEW_WORKERS = [
    ("Tahmid Hasan", "tahmid.worker@example.com",
     "Graphic designer for shops and small brands. Logos, signboards and social media posts.", 5, ["Logo design"]),
    ("Lamia Sultana", "lamia.worker@example.com",
     "Fresh graduate in fine arts. I design clean logos and translate menus and flyers.", 1,
     ["Logo design", "Bangla–English translation"]),
]

# finished tasks that give Tahmid his reviews (same format as seed_demo_history.TASKS)
TAHMID_TASKS = [
    ("sadia.client@example.com", "tahmid.worker@example.com", "Facebook page cover design", "Design", 1500, 60, True,
     (5, "Beautiful cover, done in two days.", ["on_time", "skilled"]),
     (5, "Clear and friendly.", ["clear_instructions"])),
    ("rahim.client@example.com", "tahmid.worker@example.com", "Price list poster", "Design", 1000, 30, True,
     (4, "Good poster, needed one round of changes.", ["good_value"]),
     (5, "Quick to approve.", ["paid_promptly"])),
]

TITLES = [
    "Logo and menu card for a new café",
    "Logo for a home-made pickle brand",
    "Signboard and logo for a tailoring shop",
    "Logo and shop banner for a mobile repair store",
    "Logo and price card for a bakery",
    "Logo and Facebook cover for a home tutoring centre",
]

# email, price (taka), delivery in days, message
APPLICATIONS = [
    ("nusrat.worker@example.com", 2800, 6,
     "I can design a warm, simple logo and matching print files. I'll share two first ideas within three days."),
    ("tahmid.worker@example.com", 3000, 5,
     "I've designed logos and price lists for local shops. You'll get three logo options and print-ready files."),
    ("lamia.worker@example.com", 2500, 7,
     "New on GIG but I love small-business branding. I'll keep you updated every day and translate any text too."),
    ("nadia.worker@example.com", 2700, 6,
     "I have designed for local shops before and can start tomorrow."),
]
BUDGET_TAKA = 3000
OPEN_JOBS = 3  # spare demo jobs, in case one is used up during a presentation


def _option(argv: list[str], name: str) -> str | None:
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else None


def _open_demo_jobs(db, demo: User) -> int:
    return db.execute(
        text("""select count(*) from gig.jobs j where j.client_user_id = :id and j.description = :mark
                  and j.status = 'funded' and j.deleted_at is null and j.hire_by_at > now()
                  and exists (select 1 from gig.proposals p where p.job_id = j.id and p.status = 'pending')"""),
        {"id": demo.id, "mark": DEMO_MARK},
    ).scalar_one()


def _fund(db, job: Job, client: User, now: datetime) -> None:
    """What payments.service.process() does after shurjoPay confirms, with demo money instead."""
    settings = dict(db.execute(select(PlatformSetting.key, PlatformSetting.value_int)).all())
    e = Escrow(job_id=job.id, client_user_id=client.id, ledger_account_id=account(db, "job_escrow", job=job.id).id,
               budget_poisha=job.budget_poisha, commission_rate_bps=settings.get("commission_rate_bps", 1000),
               auto_release_after_seconds=settings.get("auto_release_after_seconds") or 259200,
               payout_hold_seconds=settings.get("payout_hold_seconds") or 86400)
    db.add(e)
    db.flush()
    reference = f"DEMO-{uuid4().hex}"
    p = Payment(id=uuid4(), idempotency_key=reference, client_user_id=client.id, job_id=job.id, escrow_id=e.id,
                escrow_amount_poisha=job.budget_poisha, gateway_charge_poisha=0, amount_poisha=job.budget_poisha,
                expires_at=now + timedelta(minutes=30), aggregator_session_id=reference)
    db.add(p)
    db.flush()
    db.execute(text("SELECT set_config('app.actor_role', 'system', true)"))
    funds = account(db, "client_funds", owner=client.id)
    transfer(db, p, "DEPOSIT", account(db, "aggregator_clearing"), funds, p.amount_poisha)
    p.status, p.succeeded_at, p.aggregator_txn_ref, p.instrument = "succeeded", now, reference, "demo"
    tx = transfer(db, p, "HOLD", funds, account(db, "job_escrow", job=job.id), p.escrow_amount_poisha)
    e.status, e.deposited_poisha, e.held_poisha, e.funded_at = "held", job.budget_poisha, job.budget_poisha, now
    job.status = "funded"
    db.add(Receipt(kind="client_payment", user_id=client.id, job_id=job.id, payment_id=p.id, ledger_transaction_id=tx,
                   gross_poisha=p.amount_poisha, gateway_charge_poisha=0, net_poisha=p.escrow_amount_poisha))
    db.flush()


def main(argv: list[str]) -> int:
    password = _option(argv, "--password")
    if not password or len(password) < 8:
        print(__doc__)
        print("Give a --password with at least 8 characters.")
        return 2

    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        demo = db.query(User).filter(User.email == DEMO_EMAIL).one_or_none()
        people = {u.email: u for u in db.query(User).filter(User.email.in_([a[0] for a in APPLICATIONS])).all()}
        if demo is None or "nusrat.worker@example.com" not in people:
            print("Run make_demo_account and seed_demo_history first.")
            return 1

        for name, email, bio, area, skills in NEW_WORKERS:
            people[email] = _partner(db, name, email, "worker", bio, area, password, now)
            db.execute(
                text("""insert into gig.worker_skills (worker_user_id, skill_id)
                        select :id, s.id from gig.skills s where s.name_en = any(:names) on conflict do nothing"""),
                {"id": people[email].id, "names": skills},
            )
        clients = {u.email: u for u in db.query(User).filter(User.email.in_([t[0] for t in TAHMID_TASKS])).all()}
        for task in TAHMID_TASKS:
            if task[0] in clients:
                _finished_task(db, clients[task[0]].id, people[task[1]].id, task, now)

        missing = OPEN_JOBS - _open_demo_jobs(db, demo)
        if missing <= 0:
            db.commit()
            print(f"{OPEN_JOBS} demo hiring jobs already open, nothing to add.")
            return 0
        for _ in range(missing):
            _new_job(db, demo, people, now)
        db.commit()
    return 0


def _new_job(db, demo: User, people: dict[str, User], now: datetime) -> None:
    used = set(db.execute(text("select title from gig.jobs where client_user_id = :id and description = :mark"),
                          {"id": demo.id, "mark": DEMO_MARK}).scalars())
    title = next((t for t in TITLES if t not in used), None)
    round_no = 2
    while title is None:  # every title used once already
        title = next((f"{t} (round {round_no})" for t in TITLES if f"{t} (round {round_no})" not in used), None)
        round_no += 1
    escrow.actor(db, "client", demo.id)
    job = Job(client_user_id=demo.id, title=title, description=DEMO_MARK, budget_poisha=BUDGET_TAKA * 100,
              category_id=db.execute(text("select id from gig.categories where name_en = 'Design'")).scalar_one(),
              duration_value=1, duration_unit="weeks", deadline_at=now + timedelta(days=5),
              hire_by_at=now + timedelta(days=7), unpaid_expires_at=now + timedelta(days=1), is_remote=True,
              moderation_status="good", moderation_state="completed", moderation_checked_at=now,
              created_at=now - timedelta(hours=13))  # posted, then funded, then the applications arrive
    db.add(job)
    db.flush()
    _fund(db, job, demo, now - timedelta(hours=12))  # funded before the applications below arrived

    for order, (email, price, days, message) in enumerate(APPLICATIONS):
        worker = people.get(email)
        if worker is None:
            continue  # e.g. the admin-review demo members weren't created on this machine
        db.execute(
            text("""insert into gig.gig_worker_profiles (user_id) values (:id) on conflict do nothing"""),
            {"id": worker.id},
        )
        db.execute(
            text("""insert into gig.proposals (job_id, client_user_id, job_budget_poisha, worker_user_id,
                                               cover_letter, bid_poisha, delivery_value, delivery_unit, created_at)
                    values (:job, :client, :budget, :worker, :message, :bid, :days, 'days', :at)"""),
            {"job": job.id, "client": demo.id, "budget": job.budget_poisha, "worker": worker.id,
             "message": message, "bid": price * 100, "days": days, "at": now - timedelta(hours=10 - order)},
        )
    print(f'Demo hiring job ready: "{title}" with {len(APPLICATIONS)} applicants.')


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
