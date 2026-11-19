# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Entry point of the `api` process: `python -m backend.api`.

Load the configuration, configure logging, serve the app with uvicorn on
`API_HOST:API_PORT`. uvicorn logs through the same JSON handler (`log_config=None`):
request lines carry the method, path and status, never a body.
"""

import uvicorn

from backend.api.app import create_app
from backend.config import load_config
from backend.logging_config import configure_logging


def main() -> None:
    """Serve the API until stopped."""
    config = load_config()
    configure_logging(config.log_level)
    uvicorn.run(create_app(config), host=config.api_host, port=config.api_port, log_config=None)


if __name__ == "__main__":
    main()
