# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The PO's journeys run on the real app, inside one transaction rolled back at the end of each test.

The app is the deployed one, built from the same code, with every route, service and read
model; only its unit of work (the test's session, on the compose Postgres) and its process
resources (recorded Claude answers, channels serving the journey's messages) are replaced.
Nothing reaches the product's data, no Claude call leaves the image, nothing is paid.

The rolled-back sessions and the recorded answers are the automatic tests' own
(`tests/automatic/conftest.py`, `recorded_claude.py`, `backlog_data.py`, `story_data.py`),
reused here rather than copied. `backlog_session` sets the product's own items and
waiting feedbacks aside, in this transaction only, so a journey sees its own work.
"""

import importlib.util
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

AUTOMATIC = Path(__file__).resolve().parents[2] / "automatic"
sys.path[:0] = [str(AUTOMATIC), str(AUTOMATIC / "contract")]

from journey_data import SECRET, Channel  # noqa: E402  (needs the paths above)
from recorded_claude import FakeClaude  # noqa: E402

from backend.api import dependencies  # noqa: E402
from backend.api.app import create_app  # noqa: E402
from backend.api.dependencies import ProcessResources  # noqa: E402
from backend.config import load_config  # noqa: E402


def _automatic_fixtures():
    """The automatic tests' conftest, loaded under its own name."""
    spec = importlib.util.spec_from_file_location("automatic_fixtures", AUTOMATIC / "conftest.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_fixtures = _automatic_fixtures()
engine = _fixtures.engine
session = _fixtures.session
ingest_session = _fixtures.ingest_session
analyse_session = _fixtures.analyse_session
backlog_session = _fixtures.backlog_session


@pytest.fixture
def product(backlog_session, engine):
    """The PO's product: `product(claude, channels)` is a client of the real app on the test's session.

    `claude` is a recorded Claude (`FakeClaude`, `RecordedStreams`), none by default;
    `channels` the sources read on « Analyser maintenant », an empty Airtable by default.
    """
    app = create_app(load_config())

    @contextmanager
    def unit_of_work():  # as `session_scope`: a commit, here a savepoint rolled back at the end
        yield backlog_session
        backlog_session.commit()

    app.dependency_overrides[dependencies.session] = lambda: backlog_session
    app.dependency_overrides[dependencies.open_session] = lambda: unit_of_work

    def client(claude=None, channels=None) -> TestClient:
        app.state.resources = ProcessResources(
            engine=engine,
            claude=(claude or FakeClaude()).client(),
            connectors=list(channels) if channels is not None else [Channel()],
            pseudonym_secret=SECRET,
            scheduler_interval_seconds=60,
        )
        return TestClient(app)

    return client
