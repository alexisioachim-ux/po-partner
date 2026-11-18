# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The engine built from the configuration reaches the compose Postgres."""

from backend.config import load_config
from backend.repository.database import check_connection, create_engine_from


def test_select_one_round_trip():
    check_connection(create_engine_from(load_config()))  # raises if unreachable
