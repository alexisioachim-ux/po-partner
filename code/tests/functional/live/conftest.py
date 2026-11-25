# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The deployed product, read through the portal as the PO's browser reads it.

Every live check is a read: `GET` requests, and the backlog simulation, which the API
documents as writing nothing (BRD-165). Each screen is read once per run, so all the
checks look at the same state. Inside the compose network the portal answers at
`http://portal:8080`; `PORTAL_URL` points elsewhere.
"""

import httpx
import pytest
from live_api import PORTAL_URL, TIMEOUT_SECONDS, read


@pytest.fixture(scope="session")
def portal():
    with httpx.Client(base_url=PORTAL_URL, timeout=TIMEOUT_SECONDS) as client:
        yield client


@pytest.fixture(scope="session")
def api():
    with httpx.Client(base_url=f"{PORTAL_URL}/api", timeout=TIMEOUT_SECONDS) as client:
        yield client


@pytest.fixture(scope="session")
def overview(api):
    return read(api, "/overview")


@pytest.fixture(scope="session")
def backlog(api):
    return read(api, "/backlog")


@pytest.fixture(scope="session")
def feedbacks(api):
    return read(api, "/feedbacks", limit=500)


@pytest.fixture(scope="session")
def themes(api):
    return read(api, "/themes")


@pytest.fixture(scope="session")
def settings(api):
    return {setting["key"]: setting["value"] for setting in read(api, "/settings")}
