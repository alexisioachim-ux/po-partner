# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Where the deployed portal answers, and one read of its API."""

import os
from typing import Any

import httpx

PORTAL_URL = os.environ.get("PORTAL_URL", "http://portal:8080")
TIMEOUT_SECONDS = 30.0


def read(client: httpx.Client, path: str, **params: Any) -> Any:
    """One read of the API; anything but 200 fails the check that asked."""
    response = client.get(path, params=params)
    assert response.status_code == 200, f"GET {path}: {response.status_code} {response.text[:200]}"
    return response.json()
