"""Database-backed moderation queue; Gemini runs outside the payment transaction."""
import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, or_, and_, update
from app.core.config import settings
from app.core.database import SessionLocal
from app.integrations.gemini import classify, ModerationUnavailable
from app.modules.jobs.models import Job

logger = logging.getLogger(__name__)


def now():
    return datetime.now(timezone.utc)


def run_one(session_factory=SessionLocal, only_job_id=None):
    if not settings.GEMINI_API_KEY:
        return False
    with session_factory() as db:
        cutoff = now() - timedelta(minutes=5)
        # A crashed final attempt must not leave a permanent processing badge.
        db.execute(update(Job).where(Job.moderation_state == 'processing', Job.moderation_attempts >= 3,
                   Job.moderation_started_at < cutoff).values(moderation_state='failed', moderation_error='review_timeout'))
        job = db.scalar(select(Job).where(Job.deleted_at.is_(None), Job.status != 'posted', Job.status != 'cancelled',
            Job.moderation_attempts < 3,
            or_(Job.moderation_state == 'pending',
                and_(Job.moderation_state == 'failed', Job.moderation_started_at < now() - timedelta(seconds=60)),
                and_(Job.moderation_state == 'processing', Job.moderation_started_at < cutoff)))
            .where(Job.id == only_job_id if only_job_id else True)
            .order_by(Job.created_at).with_for_update(skip_locked=True).limit(1))
        if job is None:
            db.commit()
            return False
        job_id, title, description = job.id, job.title, job.description
        started = now()
        job.moderation_state, job.moderation_started_at = 'processing', started
        job.moderation_attempts += 1
        job.moderation_model = settings.GEMINI_MODERATION_MODEL
        db.commit()
    try:
        verdict = classify(title, description)
        values = {'moderation_status': verdict.status, 'moderation_reason': verdict.reason,
                  'moderation_state': 'completed', 'moderation_checked_at': now(), 'moderation_error': None}
    except ModerationUnavailable as exc:
        # Only our sanitized error codes are persisted; never API bodies/keys.
        values = {'moderation_state': 'failed', 'moderation_error': str(exc)}
    with session_factory() as db:
        db.execute(update(Job).where(Job.id == job_id, Job.moderation_state == 'processing',
                   Job.moderation_started_at == started).values(**values))
        db.commit()
    return True


async def worker_loop():
    while True:
        try:
            # A bounded batch keeps startup and shutdown responsive. Claims support multiple processes.
            for _ in range(10):
                if not await asyncio.to_thread(run_one):
                    break
        except Exception as exc:
            logger.error('Moderation worker failed: %s', type(exc).__name__)
        await asyncio.sleep(15)
