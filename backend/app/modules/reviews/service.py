"""Reviews: write a review, see my reviews and the public reviews of a person.

The database already enforces the rules (see gig_schema.sql): submit_review() checks that I am
the client or the hired worker, that the payment was released, that the review window is open,
and that I review only once. It also hides both reviews until both people have written one
(double-blind). This file asks the database and turns its answers into clear messages.
"""

import re
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.modules.reviews.schemas import ReviewCreate

# The database raises errors containing a code like GIG_NOT_A_PARTY when a rule is broken.
# This table turns each code into an HTTP status and a message a person can understand.
DB_RULES = {
    "GIG_NOT_A_PARTY": (403, "Only the client or the hired worker of this task can review it"),
    "GIG_REVIEW_NOT_ALLOWED": (409, "You can review a task only after its payment has been released"),
    "GIG_REVIEW_WINDOW_CLOSED": (409, "The review period for this task has ended"),
    "GIG_CONTACT_DETAILS_NOT_ALLOWED": (422, "Please do not put phone numbers or email addresses in your review"),
}

# Ratings live on the profile of each role.
PROFILE_TABLES = {"worker": "gig_worker_profiles", "client": "client_profiles"}

# "Rahim Uddin" is shown as "Rahim U." (the same rule the v_public_reviews view uses).
SHORT_NAME_SQL = (
    "split_part({alias}.full_name, ' ', 1) || "
    "COALESCE(' ' || left(NULLIF(split_part({alias}.full_name, ' ', 2), ''), 1) || '.', '')"
)

# The labels of the tags attached to a review, in display order.
TAGS_SQL = """COALESCE(
    (SELECT array_agg(t.label_en ORDER BY t.sort_order)
       FROM gig.review_tag_links l
       JOIN gig.review_tags t ON t.code = l.tag_code AND t.for_role = l.reviewee_role
      WHERE l.review_id = r.id),
    '{}')"""

# True when the review r was written by the person :uid (reviewer_role says which side they were).
WRITTEN_BY_ME_SQL = """((r.reviewer_role = 'client' AND r.client_user_id = :uid)
                     OR (r.reviewer_role = 'worker' AND r.worker_user_id = :uid))"""


# ---------- small helpers ----------


def _act_as(db: Session, user_id: UUID) -> None:
    """Tell the database who is calling. Its functions and security rules read this."""
    db.execute(text("select set_config('app.user_id', :uid, true)"), {"uid": str(user_id)})


def _raise_for_db_error(exc: DBAPIError) -> None:
    """Turn a database rule error into a clear HTTP error. Unknown errors are re-raised."""
    # 1) Our own rule codes (GIG_...), found in the error text with a regular expression.
    original = getattr(exc, "orig", None)
    match = re.search(r"GIG_[A-Z_]+", str(original))
    if match and match.group(0) in DB_RULES:
        code, message = DB_RULES[match.group(0)]
        raise HTTPException(code, message) from exc

    # 2) Standard PostgreSQL error codes (sqlstate) for constraint violations.
    sqlstate = getattr(original, "sqlstate", None)
    if sqlstate == "23505":  # unique violation: one review per person per task
        raise HTTPException(status.HTTP_409_CONFLICT, "You have already reviewed this task") from exc
    if sqlstate == "23503":  # foreign key violation: a tag that does not exist for this person
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "One of the selected tags cannot be used") from exc
    raise exc


def _my_review_out(row) -> dict:
    """A review I wrote, as ReviewOut. is_visible False means it is still double-blind."""
    return {
        "id": row["id"],
        "job_id": row["job_id"],
        "rating": row["rating"],
        "comment": row["comment"],
        "tags": list(row["tags"]),
        "created_at": row["created_at"],
        "visible_at": row["visible_at"],
        "is_visible": row["visible_at"] is not None,
    }


def _public_review_out(row, reviewer_name: str) -> dict:
    """A revealed review as anyone sees it (PublicReviewOut)."""
    return {
        "id": row["id"],
        "reviewer_name": reviewer_name,
        "rating": row["rating"],
        "comment": row["comment"],
        "tags": list(row["tags"]),
        "posted_at": row["visible_at"],
    }


# ---------- tags ----------


def list_tags(db: Session, user_id: UUID, role: str) -> dict:
    """The tags I can pick for a person who has this role (worker or client)."""
    _act_as(db, user_id)
    rows = (
        db.execute(
            text(
                """select code, label_en, is_positive from gig.review_tags
                   where for_role = :role and is_active order by sort_order"""
            ),
            {"role": role},
        )
        .mappings()
        .all()
    )
    return {"items": [{"code": r["code"], "label": r["label_en"], "is_positive": r["is_positive"]} for r in rows]}


# ---------- write a review ----------


def get_my_review(db: Session, user_id: UUID, review_id: UUID) -> dict:
    """One review I wrote. WRITTEN_BY_ME_SQL makes sure nobody can read someone else's hidden review."""
    _act_as(db, user_id)
    row = (
        db.execute(
            text(
                f"""select r.id, r.job_id, r.rating, r.comment, r.visible_at, r.created_at, {TAGS_SQL} as tags
                    from gig.reviews r
                    where r.id = :id and {WRITTEN_BY_ME_SQL}"""
            ),
            {"id": review_id, "uid": user_id},
        )
        .mappings()
        .first()
    )
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Review not found")
    return _my_review_out(row)


def submit_review(db: Session, user_id: UUID, data: ReviewCreate) -> dict:
    """Save my review through the database function gig.submit_review().

    The function checks everything (I am the client or hired worker, payment released, window open,
    not reviewed yet), saves the review and tags, reveals both reviews if the other side already
    reviewed, updates the rating, and notifies the other person.
    """
    _act_as(db, user_id)  # the function reads who I am from here; the client cannot fake it
    try:
        review_id = db.execute(
            text(
                """select gig.submit_review(cast(:job as uuid), cast(:rating as integer),
                                            cast(:comment as text), cast(:tags as text[]))"""
            ),
            {"job": str(data.job_id), "rating": data.rating, "comment": data.comment, "tags": data.tags},
        ).scalar_one()
        db.commit()
    except DBAPIError as exc:
        db.rollback()  # nothing from the failed attempt is kept
        _raise_for_db_error(exc)

    # Return the saved review in the same shape as GET, with its tags.
    return get_my_review(db, user_id, review_id)


# ---------- the review screen of one task ----------


def get_job_review_state(db: Session, user_id: UUID, job_id: UUID) -> dict:
    """Everything the review page of one task needs (JobReviewState).

    Step 1: load the task, but only if I am its client or hired worker (else 404).
    Step 2: load my review and, only if it has been revealed, theirs.
    Step 3: work out whether I can review now, and if not, why.
    """
    _act_as(db, user_id)
    job = (
        db.execute(
            text(
                f"""select j.id, j.title, j.status, j.client_user_id,
                           case when j.status = 'payment_released'
                                then j.status_changed_at + make_interval(secs => gig.setting_int('review_window_seconds'))
                           end as review_deadline,
                           coalesce(now() > j.status_changed_at
                                    + make_interval(secs => gig.setting_int('review_window_seconds')), false) as window_closed,
                           cu.id as counterpart_id, {SHORT_NAME_SQL.format(alias="cu")} as counterpart_name
                    from gig.jobs j
                    left join gig.users cu
                           on cu.id = case when j.client_user_id = :uid then j.hired_worker_user_id
                                           else j.client_user_id end
                    where j.id = :job and :uid in (j.client_user_id, j.hired_worker_user_id)"""
            ),
            {"job": job_id, "uid": user_id},
        )
        .mappings()
        .first()
    )
    if job is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task not found")

    my_role = "client" if job["client_user_id"] == user_id else "worker"

    # Mine always; the other person's only once the database has revealed it (double-blind).
    rows = (
        db.execute(
            text(
                f"""select r.id, r.job_id, r.reviewer_role, r.rating, r.comment, r.visible_at, r.created_at,
                           {TAGS_SQL} as tags
                    from gig.reviews r
                    where r.job_id = :job
                      and (r.reviewer_role = :role or (r.visible_at is not null and r.hidden_at is null))"""
            ),
            {"job": job_id, "role": my_role},
        )
        .mappings()
        .all()
    )
    mine = next((r for r in rows if r["reviewer_role"] == my_role), None)
    theirs = next((r for r in rows if r["reviewer_role"] != my_role), None)
    # Even while their review is hidden, I may know THAT they reviewed (not what they wrote).
    they_reviewed = theirs is not None or bool(
        db.execute(
            text("select 1 from gig.reviews where job_id = :job and reviewer_role <> :role"),
            {"job": job_id, "role": my_role},
        ).first()
    )

    # The first rule that blocks me becomes the message on the page; None means I can review.
    reason = None
    if job["status"] != "payment_released":
        reason = "Reviews open once the payment has been released"
    elif mine is not None:
        reason = "You have already reviewed this task"
    elif job["window_closed"]:
        reason = "The review period for this task has ended"

    return {
        "job_id": job["id"],
        "job_title": job["title"],
        "job_status": job["status"],
        "my_role": my_role,
        "counterpart_user_id": job["counterpart_id"],
        "counterpart_name": job["counterpart_name"],
        "can_review": reason is None,
        "reason": reason,
        "review_deadline": job["review_deadline"],
        "they_reviewed": they_reviewed,
        "my_review": _my_review_out(mine) if mine else None,
        "their_review": _public_review_out(theirs, job["counterpart_name"] or "User") if theirs else None,
    }


def list_pending_reviews(db: Session, user_id: UUID, *, limit: int = 50) -> dict:
    """Tasks whose payment was released and that I have not reviewed yet."""
    _act_as(db, user_id)
    rows = (
        db.execute(
            text(
                f"""select j.id as job_id, j.title, j.status_changed_at as released_at,
                           case when j.client_user_id = :uid then 'client' else 'worker' end as my_role,
                           {SHORT_NAME_SQL.format(alias="cu")} as counterpart_name
                    from gig.jobs j
                    left join gig.users cu
                           on cu.id = case when j.client_user_id = :uid then j.hired_worker_user_id
                                           else j.client_user_id end
                    where j.status = 'payment_released'
                      and :uid in (j.client_user_id, j.hired_worker_user_id)
                      and not exists (
                            select 1 from gig.reviews r
                            where r.job_id = j.id
                              and r.reviewer_role = case when j.client_user_id = :uid then 'client' else 'worker' end)
                    order by j.status_changed_at desc
                    limit :limit"""
            ),
            {"uid": user_id, "limit": limit},
        )
        .mappings()
        .all()
    )
    items = [
        {
            "job_id": r["job_id"],
            "job_title": r["title"],
            "my_role": r["my_role"],
            "counterpart_name": r["counterpart_name"],
            "released_at": r["released_at"],
        }
        for r in rows
    ]
    return {"items": items}


# ---------- public reviews of a person ----------


def list_user_reviews(db: Session, viewer_id: UUID, user_id: UUID, role: str, *, limit: int, offset: int) -> dict:
    """The revealed reviews a person received in the given role, with their rating summary."""
    # The summary is read from the profile table (kept up to date by a trigger); the reviews come
    # from the v_public_reviews view, which already hides unrevealed and staff-hidden reviews.
    _act_as(db, viewer_id)
    profile = (
        db.execute(
            text(
                f"""select rating_count, rating_avg, rating_1, rating_2, rating_3, rating_4, rating_5
                    from gig.{PROFILE_TABLES[role]} where user_id = :id"""
            ),
            {"id": user_id},
        )
        .mappings()
        .first()
    )
    if profile is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile not found")

    params = {"id": user_id, "role": role}
    total = db.execute(
        text("select count(*) from gig.v_public_reviews where reviewee_user_id = :id and reviewee_role = :role"),
        params,
    ).scalar_one()
    rows = (
        db.execute(
            text(
                """select id, reviewer_display_name, rating, comment, tags, visible_at
                   from gig.v_public_reviews
                   where reviewee_user_id = :id and reviewee_role = :role
                   order by visible_at desc
                   limit :limit offset :offset"""
            ),
            {**params, "limit": limit, "offset": offset},
        )
        .mappings()
        .all()
    )
    summary = {
        "rating_count": profile["rating_count"],
        "rating_avg": float(profile["rating_avg"]) if profile["rating_avg"] is not None else None,
        "distribution": {stars: profile[f"rating_{stars}"] for stars in range(1, 6)},
    }
    return {
        "user_id": user_id,
        "role": role,
        "summary": summary,
        "items": [_public_review_out(r, r["reviewer_display_name"]) for r in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }




# ---------- reply to a review ----------


def reply_to_review(db: Session, user_id: UUID, review_id: UUID, reply: str) -> dict:
    """The reviewed person answers a public review, once."""
    _act_as(db, user_id)
    # Step 1: load the review, and work out who it is about (the reviewee).
    row = (
        db.execute(
            text(
                """select id, reply, visible_at, hidden_at,
                          case reviewee_role when 'worker' then worker_user_id
                                             else client_user_id end as reviewee_id
                   from gig.reviews where id = :id"""
            ),
            {"id": review_id},
        )
        .mappings()
        .first()
    )
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Review not found")
    # Step 2: check the rules, one by one.
    if row["reviewee_id"] != user_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the person who was reviewed can reply")
    if row["visible_at"] is None or row["hidden_at"] is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "You can reply only to a public review")
    if row["reply"] is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "You have already replied to this review")
    # Step 3: save. "reply is null" also stops two replies sent at the same moment.
    saved = (
        db.execute(
            text(
                """update gig.reviews set reply = :reply, replied_at = now()
                   where id = :id and reply is null
                   returning id, reply, replied_at"""
            ),
            {"id": review_id, "reply": reply},
        )
        .mappings()
        .first()
    )
    if saved is None:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "You have already replied to this review")
    db.commit()
    return dict(saved)