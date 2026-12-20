from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload

from app.modules.catalog.models import Category, Skill
from app.modules.jobs.models import POISHA_PER_TAKA, Job, JobSkill
from app.modules.jobs.schemas import JobCreate, JobRead, JobUpdate
from app.modules.locations.models import Area, District
from app.modules.payments.models import Escrow
from app.modules.platform.models import PlatformSetting
from app.modules.profiles.models import ClientProfile

# Defaults from gig_schema.sql for databases provisioned by Alembic.
JOB_SETTINGS = {
    "budget_max_poisha": 10_000_000,
    "hire_window_seconds": 604_800,
    "unpaid_job_expiry_seconds": 604_800,
}


def _settings(db: Session) -> dict[str, int]:
    values = db.execute(
        select(PlatformSetting.key, PlatformSetting.value_int)
        .where(PlatformSetting.key.in_(JOB_SETTINGS), PlatformSetting.value_int.is_not(None))
    )
    return {**JOB_SETTINGS, **dict(values.tuples().all())}


def _require_client(db: Session, user_id: UUID) -> None:
    if db.get(ClientProfile, user_id) is None:
        raise HTTPException(403, "Only clients can write tasks")


def _set_job_actor(db: Session, user_id: UUID, reason: str = "") -> None:
    db.execute(
        text(
            "SELECT set_config('app.actor_role', 'client', true), "
            "set_config('app.user_id', :user_id, true), set_config('app.reason', :reason, true)"
        ),
        {"user_id": str(user_id), "reason": reason},
    )


def _validate_category(db: Session, category_id: int) -> None:
    category = db.get(Category, category_id)
    if category is None or not category.is_active:
        raise HTTPException(422, "Choose an active job category")


def _validate_skills(db: Session, skill_ids: list[int]) -> None:
    if not skill_ids:
        return
    if len(set(skill_ids)) != len(skill_ids):
        raise HTTPException(422, "Select each skill only once")
    active_ids = set(db.scalars(select(Skill.id).where(Skill.id.in_(skill_ids), Skill.is_active.is_(True))))
    if active_ids != set(skill_ids):
        raise HTTPException(422, "Choose active skills from the skill catalog")


def _location(db: Session, is_remote: bool, area_id: int | None) -> tuple[int | None, int | None, int | None]:
    if is_remote:
        if area_id is not None:
            raise HTTPException(422, "Remote tasks cannot have an area")
        return None, None, None
    if area_id is None:
        raise HTTPException(422, "An area is required for an on-site task")

    location = db.execute(
        select(Area.district_id, District.division_id)
        .join(District, District.id == Area.district_id)
        .where(Area.id == area_id, Area.is_active.is_(True))
    ).one_or_none()
    if location is None:
        raise HTTPException(422, "Choose an active area")
    return area_id, location.district_id, location.division_id


def _validate_budget(budget: int, settings: dict[str, int]) -> None:
    maximum_tk = settings["budget_max_poisha"] // POISHA_PER_TAKA
    if budget > maximum_tk:
        raise HTTPException(422, f"Budget must be at most {maximum_tk} Tk")


def _hire_by(deadline: datetime, settings: dict[str, int], now: datetime) -> datetime:
    if deadline <= now:
        raise HTTPException(422, "The application deadline must be in the future")
    try:
        return deadline + timedelta(seconds=settings["hire_window_seconds"])
    except OverflowError as error:
        raise HTTPException(422, "The application deadline is too far in the future") from error


def _visible_jobs():
    return select(Job).options(selectinload(Job.skill_links)).where(Job.deleted_at.is_(None))


def list_jobs(db: Session, *, limit: int, offset: int, user_id: UUID | None = None) -> list[Job]:
    return list(db.scalars(_visible_jobs().where((Job.moderation_status.is_distinct_from('bad')) | (Job.client_user_id == user_id)).order_by(Job.created_at.desc(), Job.id.desc()).limit(limit).offset(offset)))


def get_job(db: Session, job_id: UUID, user_id: UUID | None = None) -> Job:
    job = db.scalar(_visible_jobs().where(Job.id == job_id, (Job.moderation_status.is_distinct_from('bad')) | (Job.client_user_id == user_id)))
    if job is None:
        raise HTTPException(404, "Task not found")
    return job


def _editable_job(db: Session, job_id: UUID, user_id: UUID) -> Job:
    _require_client(db, user_id)
    job = db.scalar(_visible_jobs().where(Job.id == job_id).with_for_update())
    if job is None:
        raise HTTPException(404, "Task not found")
    if job.client_user_id != user_id:
        raise HTTPException(403, "Only the task owner can change it")
    if job.status != "posted" or db.scalar(select(Escrow.id).where(Escrow.job_id == job.id)) is not None:
        raise HTTPException(409, "Only posted tasks without a checkout can be changed or deleted")
    return job


def _save_job(db: Session, job: Job) -> JobRead:
    db.flush()
    db.refresh(job)
    result = JobRead.model_validate(job)
    db.commit()
    return result


def create_job(db: Session, user_id: UUID, data: JobCreate) -> JobRead:
    _require_client(db, user_id)
    settings = _settings(db)
    _validate_category(db, data.category_id)
    _validate_skills(db, data.skill_ids)
    _validate_budget(data.budget_tk, settings)
    area_id, district_id, division_id = _location(db, data.is_remote, data.area_id)
    now = datetime.now(timezone.utc)

    job = Job(
        **data.model_dump(exclude={"area_id", "budget_tk", "skill_ids"}),
        budget_poisha=data.budget_tk * POISHA_PER_TAKA,
        client_user_id=user_id,
        skill_links=[JobSkill(skill_id=skill_id) for skill_id in data.skill_ids],
        area_id=area_id,
        district_id=district_id,
        division_id=division_id,
        hire_by_at=_hire_by(data.deadline_at, settings, now),
        unpaid_expires_at=now + timedelta(seconds=settings["unpaid_job_expiry_seconds"]),
    )
    _set_job_actor(db, user_id)
    db.add(job)
    return _save_job(db, job)


def update_job(db: Session, job_id: UUID, user_id: UUID, data: JobUpdate) -> JobRead:
    job = _editable_job(db, job_id, user_id)
    changes = data.model_dump(exclude_unset=True)
    if not changes:
        return JobRead.model_validate(job)

    if "skill_ids" in changes:
        skill_ids = changes.pop("skill_ids")
        _validate_skills(db, skill_ids)
        existing = {link.skill_id: link for link in job.skill_links}
        job.skill_links = [existing[skill_id] if skill_id in existing else JobSkill(skill_id=skill_id) for skill_id in skill_ids]
    if "category_id" in changes:
        _validate_category(db, changes["category_id"])
    now = datetime.now(timezone.utc)
    if "budget_tk" in changes or "deadline_at" in changes:
        settings = _settings(db)
        if "budget_tk" in changes:
            budget_tk = changes.pop("budget_tk")
            _validate_budget(budget_tk, settings)
            changes["budget_poisha"] = budget_tk * POISHA_PER_TAKA
        if "deadline_at" in changes:
            job.hire_by_at = _hire_by(changes["deadline_at"], settings, now)

    if "is_remote" in changes or "area_id" in changes:
        is_remote = changes.get("is_remote", job.is_remote)
        area_id = changes.get("area_id", None if is_remote else job.area_id)
        job.area_id, job.district_id, job.division_id = _location(db, is_remote, area_id)

    for field, value in changes.items():
        if field != "area_id":
            setattr(job, field, value)
    job.updated_at = now
    job.version += 1
    return _save_job(db, job)


def delete_job(db: Session, job_id: UUID, user_id: UUID) -> None:
    job = _editable_job(db, job_id, user_id)
    _set_job_actor(db, user_id, "client_cancelled")
    now = datetime.now(timezone.utc)
    job.status = "cancelled"
    job.cancellation_reason = "client_cancelled"
    job.deleted_at = job.updated_at = job.status_changed_at = now
    job.version += 1
    db.commit()
