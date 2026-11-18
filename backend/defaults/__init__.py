# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Default values of the `settings` table, seeded at process start for the keys that are absent.

`settings.json` holds scalar defaults; `rulebooks/<name>.md` (from M6) holds the
rulebooks, seeded as `rulebook.<name>`. JSON cannot carry the copyright line
(CLAUDE.md rule 11).
"""

from pathlib import Path

DEFAULTS_DIR = Path(__file__).resolve().parent
