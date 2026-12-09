"""The signed-in user's own profile: name, service area, bio and skills (workers)."""

from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from app.core.database import DB_SCHEMA
from app.modules.catalog.models import Category, Skill
from app.modules.locations.models import Area, District, Division
from app.modules.profiles.models import ClientProfile, GigWorkerProfile, WorkerSkill
from app.modules.profiles.schemas import (
    AreaOut,
    DistrictOut,
    DivisionOut,
    ProfileOut,
    ProfileUpdate,
    SkillOut,
)
from app.modules.users.models import User


class ProfileError(Exception):
    """Base class for profile problems. Same reply shape as auth errors (detail + code)."""

    status_code = 400
    error_code: str | None = None

    def __init__(self, message: str = "", **extra):
        super().__init__(message)
        self.extra = extra


class UnknownArea(ProfileError):
    error_code = "unknown_area"


class UnknownSkill(ProfileError):
    error_code = "unknown_skill"


class TooManySkills(ProfileError):
    error_code = "too_many_skills"


class NotAWorker(ProfileError):
    status_code = 403
    error_code = "not_a_worker"


def _max_skills(db: Session) -> int:
    value = db.scalar(
        text(f"select value_int from {DB_SCHEMA}.platform_settings where key = 'max_skills_per_worker'")
    )
    return int(value) if value is not None else 15


def _profiles(db: Session, user: User, lock: bool = False):
    def get(model):
        statement = select(model).where(model.user_id == user.id)
        return db.scalar(statement.with_for_update() if lock else statement)

    return get(ClientProfile), get(GigWorkerProfile)


def _to_profile(db: Session, user: User) -> ProfileOut:
    client, worker = _profiles(db, user)
    roles = [role for role, profile in (("client", client), ("worker", worker)) if profile is not None]

    skill_ids: list[int] = []
    if worker is not None:
        skill_ids = list(
            db.scalars(
                select(WorkerSkill.skill_id)
                .where(WorkerSkill.worker_user_id == user.id)
                .order_by(WorkerSkill.created_at, WorkerSkill.skill_id)
            )
        )

    # Workers show their worker stats; client-only accounts show their client stats.
    main = worker or client
    rating = main.rating_avg if main is not None else None
    completed = (
        worker.completed_jobs_count if worker is not None else client.jobs_paid_count if client is not None else 0
    )
    area_id = (worker.service_area_id if worker is not None else None) or (
        client.default_area_id if client is not None else None
    )

    return ProfileOut(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        email_verified=user.email_verified_at is not None,
        mobile=user.mobile_e164,
        mobile_verified=user.mobile_verified_at is not None,
        roles=roles,
        verified=user.verification_status == "verified",
        photo_url=None,
        area_id=area_id,
        member_since=user.created_at,
        rating=float(rating) if rating is not None else None,
        completed_jobs=completed,
        bio=(worker.bio or "") if worker is not None else "",
        skill_ids=skill_ids,
    )


def get_profile(db: Session, user: User) -> ProfileOut:
    return _to_profile(db, user)


def update_profile(db: Session, user: User, data: ProfileUpdate) -> ProfileOut:
    changes = data.model_dump(exclude_unset=True)
    client, worker = _profiles(db, user, lock=True)

    if "area_id" in changes and changes["area_id"] is not None:
        if db.scalar(select(Area.id).where(Area.id == changes["area_id"], Area.is_active)) is None:
            raise UnknownArea("Choose an area from the list")

    if changes.get("full_name") is not None:
        user.full_name = changes["full_name"]

    if "area_id" in changes:
        # One area for the whole account: a client's default job area and a worker's service area.
        if client is not None:
            client.default_area_id = changes["area_id"]
        if worker is not None:
            worker.service_area_id = changes["area_id"]

    if changes.get("bio") is not None and worker is not None:
        worker.bio = changes["bio"] or None

    db.commit()
    db.refresh(user)
    return _to_profile(db, user)


def update_skills(db: Session, user: User, skill_ids: list[int]) -> ProfileOut:
    _, worker = _profiles(db, user, lock=True)
    if worker is None:
        raise NotAWorker("Only workers can list skills")

    wanted = list(dict.fromkeys(skill_ids))  # drop duplicates, keep order
    limit = _max_skills(db)
    if len(wanted) > limit:
        raise TooManySkills(f"You can list at most {limit} skills", max_skills=limit)

    if wanted:
        found = set(db.scalars(select(Skill.id).where(Skill.id.in_(wanted), Skill.is_active)))
        if found != set(wanted):
            raise UnknownSkill("One or more skills are not available")

    current = set(db.scalars(select(WorkerSkill.skill_id).where(WorkerSkill.worker_user_id == user.id)))
    removed = current - set(wanted)
    if removed:
        db.execute(
            delete(WorkerSkill).where(WorkerSkill.worker_user_id == user.id, WorkerSkill.skill_id.in_(removed))
        )
    for skill_id in wanted:
        if skill_id not in current:
            db.add(WorkerSkill(worker_user_id=user.id, skill_id=skill_id))

    db.commit()
    return _to_profile(db, user)


def list_skills(db: Session) -> list[SkillOut]:
    rows = db.execute(
        select(Skill.id, Skill.name_en, Category.name_en)
        .join(Category, Category.id == Skill.category_id, isouter=True)
        .where(Skill.is_active)
        .order_by(Category.name_en, Skill.name_en)
    )
    return [SkillOut(id=id_, name=name, category=category or "Other") for id_, name, category in rows]


def list_divisions(db: Session) -> list[DivisionOut]:
    """Divisions → districts → active areas, keeping only branches that have areas."""
    divisions = db.scalars(select(Division).order_by(Division.sort_order, Division.name_en)).all()
    districts = db.scalars(select(District).order_by(District.name_en)).all()
    areas = db.scalars(select(Area).where(Area.is_active).order_by(Area.name_en)).all()

    areas_by_district: dict[int, list[AreaOut]] = {}
    for area in areas:
        areas_by_district.setdefault(area.district_id, []).append(AreaOut(id=area.id, name=area.name_en))

    districts_by_division: dict[int, list[DistrictOut]] = {}
    for district in districts:
        if district.id in areas_by_district:
            districts_by_division.setdefault(district.division_id, []).append(
                DistrictOut(id=district.id, name=district.name_en, areas=areas_by_district[district.id])
            )

    return [
        DivisionOut(id=division.id, name=division.name_en, districts=districts_by_division[division.id])
        for division in divisions
        if division.id in districts_by_division
    ]
