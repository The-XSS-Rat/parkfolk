"""Simulation worker: runs queued park-month jobs and closes turns whose deadline passed.

Runs as a thread inside the API process (default) or on its own:
    python -m parkgame.worker
"""
from __future__ import annotations

import logging
import threading
import time
import traceback

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import Settings
from .hub import Hub
from .models import Game, Job, MonthResultRecord, ParkRecord, ReplayRecord, utcnow
from .sim.engine import SimParams, simulate_month

log = logging.getLogger("parkgame.worker")


def _empty_result(state: dict, weather: list[dict]) -> dict:
    return {
        "guests": 0, "avg_mood": 0.0, "income": {"entry": 0, "rides": 0, "shops": 0},
        "expenses": {"upkeep": 0, "wages": 0, "interest": 0, "stock": 0}, "profit": 0,
        "money": state.get("money", 0), "rating": state.get("rating", 500),
        "reputation": state.get("reputation", 500), "weather": weather, "events": [],
        "thoughts": [], "rides": [],
        "heat": {"crowd": [], "litter": [], "mood": []},
    }


def run_job(db: Session, job: Job, settings: Settings) -> None:
    from .turns import region_event

    park = db.get(ParkRecord, job.park_id)
    pl = job.payload
    state = park.committed
    try:
        out = simulate_month(
            state, pl["weather"], pl["daily_visitors"], pl["event"], pl["seed"],
            params=SimParams(price_tolerance=pl["price_tolerance"], breakdowns=pl["breakdowns"]),
        )
        result, end_state, replays = out.result, out.end_state, out.replays
        job.status = "done"
    except Exception:  # a broken park must not stall the whole game
        log.exception("job %s failed", job.id)
        job.error = traceback.format_exc()[-4000:]
        job.status = "failed"
        result, end_state, replays = _empty_result(state, pl["weather"]), dict(state), []
    result = dict(result)
    result["weather"] = [{"day": i + 1, **w} for i, w in enumerate(result.get("weather", []))]
    events = region_event(pl.get("event"))
    for e in result.get("events", []):
        events.append({"name": e.get("key", "").replace("_", " ").capitalize(), **e})
    result["events"] = events
    result["share"] = round(float(pl.get("share", 0.0)), 4)
    old = db.scalar(select(MonthResultRecord).where(
        MonthResultRecord.park_id == park.id, MonthResultRecord.month == job.month))
    if old:
        db.delete(old)
        db.flush()
    db.add(MonthResultRecord(game_id=job.game_id, park_id=park.id, month=job.month,
                             result=result, end_state=end_state))
    for day, rp in enumerate(replays, start=1):
        db.add(ReplayRecord(park_id=park.id, month=job.month, day=day, data=rp))


def _claim(db: Session, game_id: int | None) -> Job | None:
    q = select(Job).where(Job.status == "queued").order_by(Job.id).limit(1)
    if game_id is not None:
        q = q.where(Job.game_id == game_id)
    job = db.scalar(q)
    if job is None:
        return None
    job.status = "running"
    job.claimed_at = utcnow()
    db.commit()
    return job


def process_jobs(db: Session, settings: Settings, hub: Hub, *, limit: int | None = None,
                 game_id: int | None = None) -> int:
    """Run up to `limit` queued jobs; when a game's month has no jobs left, finish that month."""
    from .turns import finish_month

    n = 0
    while limit is None or n < limit:
        job = _claim(db, game_id)
        if job is None:
            break
        run_job(db, job, settings)
        db.commit()
        n += 1
        left = db.scalar(select(func.count()).select_from(Job).where(
            Job.game_id == job.game_id, Job.month == job.month,
            Job.status.in_(("queued", "running"))))
        if not left:
            game = db.get(Game, job.game_id)
            if game is not None and game.processing and game.month == job.month:
                finish_month(db, game, settings, hub)
    return n


def requeue_stale(db: Session, older_than_s: float = 900) -> int:
    """Jobs left 'running' by a crashed worker go back to the queue."""
    from datetime import timedelta

    cutoff = utcnow() - timedelta(seconds=older_than_s)
    jobs = db.scalars(select(Job).where(Job.status == "running", Job.claimed_at < cutoff)).all()
    for j in jobs:
        j.status = "queued"
    db.commit()
    return len(jobs)


def run_forever(sessionmaker, settings: Settings, hub: Hub, stop: threading.Event,
                interval: float = 1.0) -> None:
    from .turns import check_deadlines

    log.info("worker started")
    with sessionmaker() as db:
        requeue_stale(db, older_than_s=0)
    while not stop.is_set():
        try:
            with sessionmaker() as db:
                check_deadlines(db, settings, hub)
                busy = process_jobs(db, settings, hub, limit=1)
        except Exception:
            log.exception("worker loop error")
            busy = 0
        if not busy:
            stop.wait(interval)
    log.info("worker stopped")


def main() -> None:  # pragma: no cover - manual entry point
    from .db import Base, make_engine, make_sessionmaker

    logging.basicConfig(level=logging.INFO)
    settings = Settings()
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    stop = threading.Event()
    try:
        run_forever(make_sessionmaker(engine), settings, Hub(), stop)
    except KeyboardInterrupt:
        stop.set()


if __name__ == "__main__":  # pragma: no cover
    main()
