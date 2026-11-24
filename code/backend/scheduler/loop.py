# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The timer loop of flow A (HLD-012): one `scheduler_run` row per interval, the steps in order.

Each run opens its `scheduler_run` row, then runs its steps, each in its own unit
of work: ingest from each source, then analyse one batch, then prioritise one
batch (M11), then draft the stories of Must items without one when the switch is
on (M17), then the nightly review, which skips itself on most runs (M28). At
start, before the first run, it closes the runs a kill left open and puts the
starting backlog in place (M9). A failing step is recorded in the run's `errors`
(its class and message, never content) and the next steps still run: an Airtable
outage does not stop the analysis of what was already ingested. The run ends
`failed` when a step failed, else `ok`, with the counts of every step
(`ingest.airtable.stored`, `analyse.analysed`, ...).

The interval counts from the start of a run, so a run longer than the interval is
followed at once by the next. A stop (SIGTERM, SIGINT) is honoured between runs:
a run that started finishes, within the stop grace period compose gives (ARC-014).
"""

import logging
import time
from collections.abc import Callable
from dataclasses import fields, is_dataclass
from functools import partial
from threading import Event
from uuid import UUID

from sqlalchemy import Engine
from sqlmodel import Session

from backend.agents.runtime import create_claude_client
from backend.config import Config
from backend.errors import describe_error
from backend.repository.database import OpenSession, session_scope
from backend.repository.scheduler_queries import close_interrupted_runs, finish_run, start_run
from backend.services.analyse import analyse_pending
from backend.services.backlog import load_starting_backlog, read_starting_backlog
from backend.services.ingest import ingest_source
from backend.services.prioritise import prioritise_pending
from backend.services.review import review_latest
from backend.services.write_story import draft_stories
from backend.sources.connectors import connectors_from
from backend.sources.source_item import SourceConnector

log = logging.getLogger("backend.scheduler")


Step = Callable[[Session, UUID], object]  # one step: the session and the run id in, a result out


def run_loop(engine: Engine, config: Config, stop: Event) -> None:
    """Run the steps every `scheduler_interval_seconds` until `stop` is set."""
    open_session = partial(session_scope, engine)
    run_until_stopped(open_session, build_steps(config), config.scheduler_interval_seconds, stop)


def run_until_stopped(
    open_session: OpenSession, steps: list[tuple[str, Step]], interval_seconds: int, stop: Event
) -> None:
    """Close interrupted runs, load the starting backlog, then one run per interval until `stop`."""
    with open_session() as session:
        interrupted = close_interrupted_runs(session)
    with open_session() as session:
        backlog_inserted = load_starting_backlog(session, read_starting_backlog())
    log.info(
        "scheduler started",
        extra={
            "interval_seconds": interval_seconds,
            "interrupted_runs_closed": interrupted,
            "starting_backlog_inserted": backlog_inserted,  # None: the analysis lock was taken
        },
    )
    while not stop.is_set():
        started = time.monotonic()
        run_once(open_session, steps)
        elapsed = time.monotonic() - started
        stop.wait(max(0.0, interval_seconds - elapsed))
    log.info("scheduler stopped")


def build_steps(config: Config) -> list[tuple[str, Step]]:
    """The steps of one run, in order, with the clients they share for the life of the process."""
    client = create_claude_client(config)
    connectors = connectors_from(config)
    secret = config.pseudonym_secret.get_secret_value()
    steps: list[tuple[str, Step]] = [
        (f"ingest.{connector.source.value}", _ingest_step(connector, secret))
        for connector in connectors
    ]
    steps.append(
        ("analyse", lambda session, run_id: analyse_pending(session, client, connectors, run_id))
    )
    steps.append(
        ("prioritise", lambda session, run_id: prioritise_pending(session, client, run_id))
    )
    steps.append(("draft_stories", lambda session, run_id: draft_stories(session, client, run_id)))
    steps.append(("review", lambda session, run_id: review_latest(session, client, run_id)))
    return steps


def run_once(open_session: OpenSession, steps: list[tuple[str, Step]]) -> None:
    """One run: its row, its steps, its outcome. Never raises, so the loop goes on."""
    try:
        with open_session() as session:
            run_id = start_run(session)
    except Exception:  # the database is unreachable: the next run tries again
        log.exception("run not started")
        return
    counts: dict[str, int] = {}
    errors: list[str] = []
    for name, step in steps:
        try:
            with open_session() as session:
                result = step(session, run_id)
        except Exception as error:  # recorded on the run; the next steps still run
            log.exception("step failed", extra={"step": name, "run_id": str(run_id)})
            errors.append(f"{name}: {describe_error(error)}")
            continue
        counts.update(_counts(name, result))
    try:
        with open_session() as session:
            finish_run(session, run_id, counts, errors)
    except Exception:
        log.exception("run not finished", extra={"run_id": str(run_id)})
        return
    log.info("run done", extra={"run_id": str(run_id), "counts": counts, "errors": len(errors)})


def _ingest_step(connector: SourceConnector, secret: str) -> Step:
    """The ingest of one source, as a step."""
    return lambda session, run_id: ingest_source(session, connector, secret)


def _counts(step: str, result: object) -> dict[str, int]:
    """The whole-number fields of a step's result, keyed `<step>.<field>`; flags count as 0 or 1."""
    if not is_dataclass(result):
        return {}
    counts = {}
    for field in fields(result):
        value = getattr(result, field.name)
        if isinstance(value, bool | int):
            counts[f"{step}.{field.name}"] = int(value)
    return counts
