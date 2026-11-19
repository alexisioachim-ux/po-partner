# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The scheduler loop on the rolled-back session: runs, counts, errors, start and stop."""

import logging
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal
from threading import Event

from sqlmodel import Session

from backend.domain.enumerations import SchedulerRunStatus
from backend.repository.scheduler_queries import INTERRUPTED, close_interrupted_runs
from backend.repository.tables import SchedulerRun
from backend.scheduler.loop import run_once, run_until_stopped


@dataclass(frozen=True)
class StepResult:
    stored: int
    busy: bool
    cost_usd: Decimal
    outcome: str | None


def units_of_work(session: Session):
    """What `session_scope` does, on the test's session: commit on success, roll back on error."""

    @contextmanager
    def unit_of_work():
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise

    return unit_of_work


def test_a_failing_step_is_recorded_and_the_next_steps_still_run(session):
    calls, run_ids = [], []

    def counting(step_session, run_id):
        calls.append("counting")
        run_ids.append(run_id)
        return StepResult(stored=3, busy=True, cost_usd=Decimal("0.1"), outcome="ok")

    def failing(step_session, run_id):
        calls.append("failing")
        raise RuntimeError("source down")

    def last(step_session, run_id):
        calls.append("last")

    steps = [("first", counting), ("second", failing), ("third", last)]
    run_once(units_of_work(session), steps)

    assert calls == ["counting", "failing", "last"]
    run = session.get(SchedulerRun, run_ids[0])
    assert run.status == SchedulerRunStatus.FAILED
    assert run.finished_at is not None
    assert run.counts == {"first.stored": 3, "first.busy": 1}  # whole numbers and flags only
    assert run.errors == ["second: RuntimeError: source down"]


def test_a_run_whose_steps_all_pass_is_ok(session):
    run_ids = []
    run_once(
        units_of_work(session), [("only", lambda step_session, run_id: run_ids.append(run_id))]
    )
    assert session.get(SchedulerRun, run_ids[0]).status == SchedulerRunStatus.OK


def test_runs_left_running_by_a_kill_are_closed_as_interrupted(session):
    stale = SchedulerRun()
    session.add(stale)
    session.commit()
    assert close_interrupted_runs(session) >= 1
    session.commit()
    session.refresh(stale)
    assert (stale.status, stale.errors) == (SchedulerRunStatus.FAILED, [INTERRUPTED])


def test_the_loop_starts_runs_until_stopped_then_stops(session, caplog):
    stop = Event()

    def stopping(step_session, run_id):
        stop.set()

    with caplog.at_level(logging.INFO, logger="backend.scheduler"):
        run_until_stopped(units_of_work(session), [("only", stopping)], 1, stop)

    records = [record for record in caplog.records if record.name == "backend.scheduler"]
    assert [record.getMessage() for record in records] == [
        "scheduler started",
        "run done",
        "scheduler stopped",
    ]
    assert records[0].interval_seconds == 1
    assert isinstance(records[0].starting_backlog_inserted, int)
