"""Demo work history so public profiles have something to show (e.g. to faculty).

Gives demo.user@example.com a bio, skills, an area, two portfolio pieces and a few finished tasks
with reviews in both directions, using three demo partners:

    Sadia Karim   sadia.client@example.com   client who hired the demo user twice
    Rahim Uddin   rahim.client@example.com   client who hired the demo user once
    Nusrat Jahan  nusrat.worker@example.com  worker the demo user hired once

The partners are verified and share the demo members' password. Run after make_demo_account:

    docker exec gig_backend python -m app.modules.public_profiles.seed_demo_history --password "..."

The finished tasks are written straight into the database as already paid and released, with no real
or sandbox money involved. Running it again changes nothing: tasks that already exist are skipped.
"""

import sys
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import text

from app import models as _models  # noqa: F401  (register every model)
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.modules.admin.accounts import placeholder_phone
from app.modules.profiles.models import ClientProfile, GigWorkerProfile
from app.modules.users.models import User

DEMO_EMAIL = "demo.user@example.com"

# name, email, role, bio, area id (Dhaka areas from the locations list)
PARTNERS = [
    ("Sadia Karim", "sadia.client@example.com", "client", "", 2),
    ("Rahim Uddin", "rahim.client@example.com", "client", "", 3),
    ("Nusrat Jahan", "nusrat.worker@example.com", "worker",
     "Home tutor for school maths and English. Patient, organised, and always on time.", 4),
]

DEMO_BIO = (
    "I'm a designer and translator in Dhaka who helps small shops and local businesses look as good as "
    "they are. Clear updates, honest timelines, and work you can be proud to show."
)
DEMO_SKILLS = ["Logo design", "Bangla–English translation", "Math tutoring"]
DEMO_PORTFOLIO = [
    ("Logo for Cha Ghor tea stall", "Hand-drawn wordmark and cup icon for a family tea stall.", "Design"),
    ("Menu translation for Spice Route", "Bangla and English menu with consistent dish names.", "Writing & Translation"),
]

# client email, worker email, title, category, price (taka), days ago finished, on time,
# (rating, comment, tags) from the client, (rating, comment, tags) from the worker
TASKS = [
    ("sadia.client@example.com", DEMO_EMAIL, "Logo for a home bakery", "Design", 2500, 75, True,
     (5, "Understood exactly what we wanted. The new logo is already on our boxes.", ["on_time", "skilled"]),
     (5, "Clear brief and quick approvals. Lovely to work with.", ["clear_instructions", "paid_promptly"])),
    ("sadia.client@example.com", DEMO_EMAIL, "Bangla-English flyer translation", "Writing & Translation", 1200, 40, True,
     (5, "Fast and accurate translation, and kept our tone.", ["on_time", "good_value"]),
     (5, "Second job together, just as smooth as the first.", ["respectful", "paid_promptly"])),
    ("rahim.client@example.com", DEMO_EMAIL, "Shop signboard design", "Design", 3000, 18, False,
     (4, "Great design. Delivered a day late, but kept me updated the whole time.", ["skilled", "friendly"]),
     (4, "Good client, though the size of the board changed halfway through.", ["respectful", "unclear_scope"])),
    (DEMO_EMAIL, "nusrat.worker@example.com", "Maths tutoring for class 8 exams", "Tutoring", 4000, 25, True,
     (5, "My nephew's marks went up a lot. Patient and well prepared.", ["on_time", "skilled", "friendly"]),
     (5, "Clear goals and always on time with the schedule.", ["clear_instructions", "respectful"])),
]


def _option(argv: list[str], name: str) -> str | None:
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else None


def _partner(db, name, email, role, bio, area_id, password, now) -> User:
    user = db.query(User).filter(User.email == email).one_or_none()
    if user is None:
        user = User(full_name=name, email=email, mobile_e164=placeholder_phone(db, "+88017"))
        db.add(user)
    user.password_hash = hash_password(password)
    user.password_updated_at = now
    user.email_verified_at = user.email_verified_at or now
    if user.status != "suspended":  # an admin's suspension survives a restart (Feature 3)
        user.status = "active"
    user.verification_status = "verified"
    user.verified_at = user.verified_at or now
    db.flush()
    if role == "client" and db.get(ClientProfile, user.id) is None:
        db.add(ClientProfile(user_id=user.id, default_area_id=area_id))
    if role == "worker" and db.get(GigWorkerProfile, user.id) is None:
        db.add(GigWorkerProfile(user_id=user.id, bio=bio, service_area_id=area_id))
    db.flush()
    return user


def _dress_demo_user(db, demo: User) -> None:
    """Bio, area, skills and portfolio, only where the demo user hasn't filled them in."""
    db.execute(
        text("""update gig.gig_worker_profiles set bio = coalesce(nullif(bio, ''), :bio),
                       service_area_id = coalesce(service_area_id, 1) where user_id = :id"""),
        {"bio": DEMO_BIO, "id": demo.id},
    )
    db.execute(text("update gig.client_profiles set default_area_id = coalesce(default_area_id, 1) where user_id = :id"),
               {"id": demo.id})
    db.execute(
        text("""insert into gig.worker_skills (worker_user_id, skill_id)
                select :id, s.id from gig.skills s where s.name_en = any(:names)
                on conflict do nothing"""),
        {"id": demo.id, "names": DEMO_SKILLS},
    )
    has_portfolio = db.execute(text("select 1 from gig.worker_portfolio_items where worker_user_id = :id limit 1"),
                               {"id": demo.id}).first()
    if not has_portfolio:
        for order, (title, description, category) in enumerate(DEMO_PORTFOLIO):
            db.execute(
                text("""insert into gig.worker_portfolio_items (worker_user_id, title, description, category_id, sort_order)
                        values (:id, :title, :description, (select id from gig.categories where name_en = :category), :order)"""),
                {"id": demo.id, "title": title, "description": description, "category": category, "order": order},
            )


def _finished_task(db, client_id: UUID, worker_id: UUID, task, now) -> bool:
    _, _, title, category, price, days_ago, on_time, from_client, from_worker = task
    exists = db.execute(text("select 1 from gig.jobs where client_user_id = :c and title = :t"),
                        {"c": client_id, "t": title}).first()
    if exists:
        return False

    posted = now - timedelta(days=days_ago + 12)
    hired = posted + timedelta(days=2)
    due = hired + timedelta(days=7)
    finished = due - timedelta(days=1) if on_time else due + timedelta(days=1)
    budget = price * 100  # money is stored in poisha
    params = {"client": client_id, "worker": worker_id, "title": title, "category": category, "budget": budget,
              "posted": posted, "hired": hired, "due": due, "finished": finished}

    job_id = db.execute(
        text("""insert into gig.jobs (client_user_id, category_id, title, description, budget_poisha,
                                      duration_value, duration_unit, deadline_at, hire_by_at, unpaid_expires_at,
                                      is_remote, moderation_status, created_at, status_changed_at)
                values (:client, (select id from gig.categories where name_en = :category), :title,
                        'Demo task for the public profile demo.', :budget, 1, 'weeks',
                        :posted + interval '5 days', :posted + interval '6 days', :posted + interval '1 day',
                        true, 'good', :posted, :posted)
                returning id"""),
        params,
    ).scalar_one()
    proposal_id = db.execute(
        text("""insert into gig.proposals (job_id, client_user_id, job_budget_poisha, worker_user_id, cover_letter,
                                           bid_poisha, delivery_value, delivery_unit, status, accepted_at,
                                           status_changed_at, created_at)
                values (:job, :client, :budget, :worker, 'I would love to help with this task.', :budget,
                        1, 'weeks', 'accepted', :hired, :hired, :posted + interval '1 day')
                returning id"""),
        {**params, "job": job_id},
    ).scalar_one()
    db.execute(
        text("""update gig.jobs set status = 'payment_released', hired_proposal_id = :proposal,
                       hired_worker_user_id = :worker, hired_proposal_status = 'accepted', hired_at = :hired,
                       started_at = :hired, due_at = :due, due_window_seconds = 604800,
                       completed_at = :finished, status_changed_at = :finished
                where id = :job"""),
        {**params, "job": job_id, "proposal": proposal_id},
    )
    for reviewer_role, (rating, comment, tags) in (("client", from_client), ("worker", from_worker)):
        review_id = db.execute(
            text("""insert into gig.reviews (job_id, client_user_id, worker_user_id, reviewer_role, rating,
                                             comment, visible_at, created_at)
                    values (:job, :client, :worker, :role, :rating, :comment, :at, :at)
                    returning id"""),
            {**params, "job": job_id, "role": reviewer_role, "rating": rating, "comment": comment,
             "at": finished + timedelta(days=1)},
        ).scalar_one()
        reviewee = "worker" if reviewer_role == "client" else "client"
        for tag in tags:
            db.execute(text("insert into gig.review_tag_links (review_id, reviewee_role, tag_code) values (:r, :role, :tag)"),
                       {"r": review_id, "role": reviewee, "tag": tag})
    return True


def _refresh_rating_columns(db, user_ids) -> None:
    """Keep the cached rating numbers on the profile rows in step (the teammates' profile page reads them)."""
    for role, table, done_column, owner in (
        ("worker", "gig_worker_profiles", "completed_jobs_count", "hired_worker_user_id"),
        ("client", "client_profiles", "jobs_paid_count", "client_user_id"),
    ):
        db.execute(
            text(f"""update gig.{table} p set
                       rating_count = s.n, rating_sum = s.total,
                       rating_1 = s.r1, rating_2 = s.r2, rating_3 = s.r3, rating_4 = s.r4, rating_5 = s.r5,
                       {done_column} = (select count(*) from gig.jobs j
                                        where j.{owner} = p.user_id and j.status = 'payment_released')
                     from (select u as user_id,
                                  count(r.id) as n, coalesce(sum(r.rating), 0) as total,
                                  count(*) filter (where r.rating = 1) as r1, count(*) filter (where r.rating = 2) as r2,
                                  count(*) filter (where r.rating = 3) as r3, count(*) filter (where r.rating = 4) as r4,
                                  count(*) filter (where r.rating = 5) as r5
                           from unnest(cast(:ids as uuid[])) u
                           left join gig.reviews r on r.{role}_user_id = u and r.reviewee_role = '{role}'
                                and r.visible_at is not null and r.hidden_at is null
                           group by u) s
                     where p.user_id = s.user_id"""),
            {"ids": [str(i) for i in user_ids]},
        )


def main(argv: list[str]) -> int:
    password = _option(argv, "--password")
    if not password or len(password) < 8:
        print(__doc__)
        print("Give a --password with at least 8 characters.")
        return 2

    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        demo = db.query(User).filter(User.email == DEMO_EMAIL).one_or_none()
        if demo is None:
            print("Create the demo account first (make_demo_account), then run this.")
            return 1
        people = {DEMO_EMAIL: demo}
        for name, email, role, bio, area in PARTNERS:
            people[email] = _partner(db, name, email, role, bio, area, password, now)
        _dress_demo_user(db, demo)
        added = sum(_finished_task(db, people[t[0]].id, people[t[1]].id, t, now) for t in TASKS)
        _refresh_rating_columns(db, [p.id for p in people.values()])
        db.commit()

    print(f"Demo work history ready ({added} new finished tasks). Partners: "
          + ", ".join(email for _, email, *_ in PARTNERS))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
