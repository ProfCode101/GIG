"""Demo data for Feature 3: at least two of every kind of case, so one can be tried out and the other
still shown afterwards.

Admin -> Reports
    open       11  two for each reason (scam, harassment, inappropriate content, fake profile, other);
                   the two "other" ones name a task the two members share;
                   Imran (3), Rafiq (2), Tanvir (2) and Arif (2) have more than one open report
    resolved    4  two ended in a suspension, one in a warning, one was filed by Demo User
    dismissed   2
Admin -> Members
    suspended   2  Karim Hossain (someone else's NID) and Mitu Chowdhury (offensive task posts)
Demo User (demo.user@example.com)
    blocked     2  Imran Kabir and Rafiq Uddin (Activity -> "Blocked members"; their profile menu says "Unblock")
    reports     2  one still open (about Imran), one closed by an admin (about Rafiq)
Other blocks    2  Sadia blocked Imran, Farhana blocked Rafiq

Runs at backend start-up when DEMO_MEMBERS_PASSWORD is set (see admin/demo_seed.py), after the
other demo seeds. It only adds what was never added: a report an admin handled, a member someone
unblocked or a suspension an admin lifted during a demo stays that way after a restart.

To put every demo case back the way it was (for example right before showing the project):

    docker exec gig_backend python -m app.modules.safety.seed_demo_safety --password x --reset

--reset deletes the reports, blocks and suspensions of the demo accounts (@example.com) only, makes
suspended demo accounts active again, and then adds everything above again.
"""

import sys

from sqlalchemy import text

from app import models as _models  # noqa: F401  (register every model)
from app.core.database import SessionLocal
from app.modules.safety.service import shared_jobs

# (reporter, reported, reason, details, hours ago, outcome, admin note, name a shared task?)
# outcome: None = still open, else (decision, hours the admin took to decide)
REPORTS = [
    # ---- open: two for every reason ----
    ("sadia.client@example.com", "rafiq.worker@example.com", "scam",
     "After I shortlisted him he asked me to send the payment to his bKash number instead of using GIG escrow, "
     "and said he would give a discount.", 140, None, None, False),
    ("jannat.client@example.com", "rafiq.worker@example.com", "scam",
     "He asked me to pay a 500 taka 'registration fee' to his personal number before he would start my task.",
     50, None, None, False),
    ("rahim.client@example.com", "imran.worker@example.com", "harassment",
     "I chose another worker for my task and he sent me several rude messages calling me names.",
     120, None, None, False),
    ("farhana.client@example.com", "tanvir.worker@example.com", "harassment",
     "He kept calling me late at night after the task was finished, even after I asked him to stop.",
     26, None, None, False),
    ("nusrat.worker@example.com", "imran.worker@example.com", "inappropriate_content",
     "His portfolio has offensive pictures that don't belong on a work platform.", 96, None, None, False),
    ("jannat.client@example.com", "tanvir.worker@example.com", "inappropriate_content",
     "His profile bio has jokes that insult women. Please ask him to remove them.", 70, None, None, False),
    ("farhana.client@example.com", "arif.new@example.com", "fake_profile",
     "His profile photo is a famous actor's picture and his work history lists jobs that never happened.",
     75, None, None, False),
    ("rahim.client@example.com", "arif.new@example.com", "fake_profile",
     "He uses the same photo and description as another account that took money from my friend.",
     20, None, None, False),
    ("tahmid.worker@example.com", "rahim.client@example.com", "other",
     "After hiring me he asked for three extra poster designs outside the agreed task and refused to update the price.",
     44, None, None, True),
    ("nusrat.worker@example.com", "sadia.client@example.com", "other",
     "She changed the delivery date twice after hiring me without telling me, then blamed me for being late.",
     30, None, None, True),
    ("demo.user@example.com", "imran.worker@example.com", "harassment",
     "He messaged me again and again asking why I didn't hire him, and used bad language.", 8, None, None, False),
    # ---- resolved ----
    ("tanvir.worker@example.com", "karim.client@example.com", "fake_profile",
     "The name on his profile doesn't match the national ID he showed me when we met for the task.",
     300, ("resolved", 20), "Checked his verification: he used another person's NID. Account suspended.", False),
    ("lamia.worker@example.com", "mitu.client@example.com", "inappropriate_content",
     "Her task descriptions use insulting words about workers from my district.",
     220, ("resolved", 10), "Second complaint about her task posts after a warning. Account suspended.", False),
    ("nadia.worker@example.com", "farhana.client@example.com", "harassment",
     "She shouted at me on the phone because the delivery was one hour late.",
     170, ("resolved", 16), "Called the member and gave her a warning. She apologised.", False),
    ("demo.user@example.com", "rafiq.worker@example.com", "scam",
     "He asked me to pay him outside GIG and promised to finish the work faster.",
     240, ("resolved", 22), "Warned him that payments outside GIG are not allowed. Thank you for reporting.", False),
    # ---- dismissed ----
    ("imran.worker@example.com", "nadia.worker@example.com", "other",
     "She got the task I applied for. I think she is using a fake account to get chosen.",
     190, ("dismissed", 12), "No sign of a fake account; the client chose her fairly.", False),
    ("rafiq.worker@example.com", "tanvir.worker@example.com", "scam",
     "He says he finishes tasks in one day, that is impossible, he must be cheating clients.",
     150, ("dismissed", 8), "Checked his tasks and payments: everything went through escrow normally.", False),
]

# (member, reason shown to them when they try to log in, who filed the report it came from)
SUSPENSIONS = [
    ("karim.client@example.com",
     "Used another person's national ID card during verification. Contact support to appeal.",
     "tanvir.worker@example.com"),
    ("mitu.client@example.com",
     "Posted tasks with insulting language about workers after a warning. Contact support to appeal.",
     "lamia.worker@example.com"),
]

BLOCKS = [  # (blocker, blocked)
    ("demo.user@example.com", "imran.worker@example.com"),
    ("demo.user@example.com", "rafiq.worker@example.com"),
    ("sadia.client@example.com", "imran.worker@example.com"),
    ("farhana.client@example.com", "rafiq.worker@example.com"),
]

DEMO_ACCOUNTS = "select id from gig.users where email like '%@example.com'"


def _id(db, email: str):
    return db.scalar(text("select id from gig.users where email = :email and deleted_at is null"), {"email": email})


def _reset(db) -> None:
    """Remove the Feature 3 data of the demo accounts only; real members are never touched."""
    db.execute(text(f"delete from gig.account_suspensions where user_id in ({DEMO_ACCOUNTS})"))
    db.execute(text(f"""delete from gig.user_reports where reporter_user_id in ({DEMO_ACCOUNTS})
                        or reported_user_id in ({DEMO_ACCOUNTS})"""))
    db.execute(text(f"""delete from gig.user_blocks where blocker_user_id in ({DEMO_ACCOUNTS})
                        or blocked_user_id in ({DEMO_ACCOUNTS})"""))
    db.execute(text("update gig.users set status = 'active' where email like '%@example.com' and status = 'suspended'"))


def _add_reports(db, admin) -> int:
    added = 0
    for reporter_email, reported_email, reason, details, hours, outcome, note, with_job in REPORTS:
        reporter, reported = _id(db, reporter_email), _id(db, reported_email)
        if reporter is None or reported is None or (outcome and admin is None):
            continue
        if db.scalar(text("select 1 from gig.user_reports where reporter_user_id = :a and reported_user_id = :b"),
                     {"a": reporter, "b": reported}):
            continue  # added before: leave it as the admin left it
        jobs = shared_jobs(db, reporter, reported, limit=1) if with_job else []
        decision, took = outcome or ("open", 0)
        db.execute(
            text("""insert into gig.user_reports (reporter_user_id, reported_user_id, job_id, reason, details,
                                                  status, handled_by, handled_at, handling_note, created_at)
                    values (:a, :b, :job, :reason, :details, cast(:status as text), :admin,
                            case when cast(:status as text) = 'open' then null
                                 else now() - make_interval(hours => :hours - :took) end,
                            :note, now() - make_interval(hours => :hours))"""),
            {"a": reporter, "b": reported, "job": jobs[0]["job_id"] if jobs else None, "reason": reason,
             "details": details, "status": decision, "admin": admin if outcome else None, "hours": hours,
             "took": took, "note": note},
        )
        added += 1
    return added


def _add_suspensions(db, admin) -> list[str]:
    suspended = []
    for email, reason, reporter_email in SUSPENSIONS:
        member = _id(db, email)
        if member is None or admin is None:
            continue
        status = db.scalar(text("select status from gig.users where id = :id"), {"id": member})
        current = db.scalar(text("select 1 from gig.account_suspensions where user_id = :id and lifted_at is null"),
                            {"id": member})
        ever = db.scalar(text("select 1 from gig.account_suspensions where user_id = :id"), {"id": member})
        if current and status == "active":  # another demo seed made it active again: it is still suspended
            db.execute(text("update gig.users set status = 'suspended' where id = :id"), {"id": member})
        elif not ever and status == "active":
            report = db.scalar(text("""select r.id from gig.user_reports r join gig.users u on u.id = r.reporter_user_id
                                       where u.email = :reporter and r.reported_user_id = :id
                                       order by r.created_at desc limit 1"""),
                               {"reporter": reporter_email, "id": member})
            db.execute(text("""insert into gig.account_suspensions (user_id, reason, report_id, suspended_by,
                                                                    suspended_at)
                               values (:id, :reason, :report, :admin,
                                       coalesce((select handled_at from gig.user_reports where id = :report), now()))"""),
                       {"id": member, "reason": reason, "report": report, "admin": admin})
            db.execute(text("update gig.users set status = 'suspended' where id = :id"), {"id": member})
            db.execute(text("""update gig.user_sessions set revoked_at = now(), revoked_reason = 'account_suspended'
                               where user_id = :id and revoked_at is null"""), {"id": member})
            suspended.append(email.split("@")[0])
    return suspended


def _add_blocks(db) -> int:
    added = 0
    for blocker_email, blocked_email in BLOCKS:
        blocker, blocked = _id(db, blocker_email), _id(db, blocked_email)
        if blocker is not None and blocked is not None:
            added += db.execute(
                text("""insert into gig.user_blocks (blocker_user_id, blocked_user_id, created_at)
                        values (:a, :b, now() - interval '3 days') on conflict do nothing"""),
                {"a": blocker, "b": blocked},
            ).rowcount
    return added


def main(argv: list[str]) -> int:
    if "--password" not in argv:  # same switch as the other demo seeds; the password itself isn't needed here
        print(__doc__)
        return 2
    with SessionLocal() as db:
        if "--reset" in argv:
            _reset(db)
        admin = db.scalar(text("""select s.user_id from gig.staff_roles s join gig.users u on u.id = s.user_id
                                  where s.role = 'admin' and u.email like '%@admin.gig.com' and u.deleted_at is null
                                  order by u.created_at limit 1"""))
        reports = _add_reports(db, admin)
        suspended = _add_suspensions(db, admin)
        # Blocks are only added together with the demo reports (first run or --reset), so a member
        # someone unblocked during a demo isn't blocked again by a restart.
        blocks = _add_blocks(db) if reports else 0
        db.commit()
    print(f"Safety demo: {reports} new report(s), {blocks} new block(s)"
          f"{', suspended ' + ', '.join(suspended) if suspended else ''}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
