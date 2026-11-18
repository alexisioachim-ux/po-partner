# tests

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

pytest. `unit/` for pure functions and configuration, `contract/` for what talks to something real (the compose Postgres, later the sources against recorded fixtures). The suite runs on the server inside the `backend` image and gates every deploy (`scripts/deploy.sh`); by hand: `docker compose run --rm test`. Never on the Mac.
