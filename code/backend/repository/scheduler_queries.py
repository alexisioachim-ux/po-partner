# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The queries of the scheduler: open a run, close it, close the runs a kill left open."""

from uuid import UUID

from sqlalchemy import update
from sqlmodel import Session

from backend.domain.enumerations import SchedulerRunStatus
from backend.repository.tables import SchedulerRun, utc_now

INTERRUPTED = "interrupted: the process stopped before the run ended"


def start_run(session: Session) -> UUID:
    """Add a `running` row and return its id; the caller commits."""
    run = SchedulerRun()
    session.add(run)
    return run.id


def finish_run(session: Session, run_id: UUID, counts: dict[str, int], errors: list[str]) -> None:
    """Close a run: `failed` when a step failed, else `ok`, with the counts of every step."""
    run = session.get(SchedulerRun, run_id)
    run.finished_at = utc_now()
    run.status = SchedulerRunStatus.FAILED if errors else SchedulerRunStatus.OK
    run.counts = counts
    run.errors = errors


def close_interrupted_runs(session: Session) -> int:
    """Mark `failed` the runs still `running`, left by a process that was killed; return how many."""
    result = session.execute(
        update(SchedulerRun)
        .where(SchedulerRun.status == SchedulerRunStatus.RUNNING)
        .values(status=SchedulerRunStatus.FAILED, finished_at=utc_now(), errors=[INTERRUPTED])
    )
    return result.rowcount
