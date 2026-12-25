"""Publish double-blind reviews whose review window has ended.

A review stays hidden until the other person also reviews. If they never do, the database function
sweep_review_visibility() publishes it once the 14-day window is over; this loop calls it regularly.
"""

import asyncio
import logging

from sqlalchemy import text

from app.core.database import SessionLocal

logger = logging.getLogger("uvicorn.error")

SWEEP_SECONDS = 600


def publish_due_reviews(session_factory=SessionLocal) -> int:
    with session_factory() as db:
        published = db.execute(text("select gig.sweep_review_visibility()")).scalar_one()
        db.commit()
        return published


async def worker_loop() -> None:
    while True:
        try:
            await asyncio.to_thread(publish_due_reviews)
        except Exception as exc:
            logger.error("Review visibility sweep failed: %s", type(exc).__name__)
        await asyncio.sleep(SWEEP_SECONDS)
