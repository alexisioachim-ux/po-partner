# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Read, write and seed the `settings` table.

Defaults live in files under `backend/defaults/`: `settings.json` for scalar
values, `rulebooks/<name>.md` for the rulebooks (seeded as `rulebook.<name>`).
Seeding inserts the keys that are absent and never touches a present one: the
PO's edits win over the defaults. Each module adds the keys it consumes to the
default file, the same rule as `backend/config.py` for the environment.
"""

import json
from pathlib import Path
from typing import Any

from sqlmodel import Session, select

from backend.domain.scoring import SCALES_SETTING, RiceScales
from backend.domain.sprints import (
    LENGTH_SETTING,
    REFERENCE_NUMBER_SETTING,
    REFERENCE_START_SETTING,
    SprintCalendar,
)
from backend.domain.trends import MIN_CHANGE_SETTING, WINDOW_WEEKS_SETTING, TrendRule
from backend.repository.tables import Setting, utc_now

RULEBOOK_PREFIX = "rulebook."


class MissingSettingError(KeyError):
    """A key the code relies on is absent: defaults not seeded, or the key was removed."""


def read_setting(session: Session, key: str) -> Any:
    """Return the value of `key`; raise `MissingSettingError` when the key is absent."""
    row = session.get(Setting, key)
    if row is None:
        raise MissingSettingError(key)
    return row.value


def read_rulebook(session: Session, name: str) -> str:
    """Return the text of the rulebook `name` (key `rulebook.<name>`); raise when absent."""
    return read_setting(session, f"{RULEBOOK_PREFIX}{name}")


def write_setting(session: Session, key: str, value: Any) -> Setting:
    """Insert `key` or replace its value; an existing key gets a new version and time."""
    row = session.get(Setting, key)
    if row is None:
        row = Setting(key=key, value=value)
        session.add(row)
        return row
    row.value = value
    row.version += 1
    row.updated_at = utc_now()
    return row


def load_defaults(defaults_dir: Path) -> dict[str, Any]:
    """The defaults as one mapping: `settings.json`, then one `rulebook.<name>` per rulebook file."""
    defaults: dict[str, Any] = json.loads(
        (defaults_dir / "settings.json").read_text(encoding="utf-8")
    )
    rulebooks_dir = defaults_dir / "rulebooks"
    if rulebooks_dir.is_dir():
        for path in sorted(rulebooks_dir.glob("*.md")):
            defaults[f"{RULEBOOK_PREFIX}{path.stem}"] = path.read_text(encoding="utf-8")
    return defaults


def seed_default_settings(session: Session, defaults_dir: Path) -> int:
    """Insert every default key that is absent, never touching a present one.

    Returns the number of keys inserted.
    """
    present = set(session.exec(select(Setting.key)).all())
    inserted = 0
    for key, value in load_defaults(defaults_dir).items():
        if key not in present:
            session.add(Setting(key=key, value=value))
            inserted += 1
    return inserted


def read_scales(session: Session) -> RiceScales:
    """The RICE scales the PO set (M11; here since M15, for the services and the read models)."""
    return RiceScales.model_validate(read_setting(session, SCALES_SETTING))


def read_trend_rule(session: Session) -> TrendRule:
    """The window and the change that make a theme rising or falling, for analyse and the themes read."""
    return TrendRule(
        window_weeks=read_setting(session, WINDOW_WEEKS_SETTING),
        min_change=read_setting(session, MIN_CHANGE_SETTING),
    )


def read_calendar(session: Session) -> SprintCalendar:
    """The PO's sprint length and reference sprint (M19), for the services and the read models."""
    return SprintCalendar(
        length_days=read_setting(session, LENGTH_SETTING),
        reference_number=read_setting(session, REFERENCE_NUMBER_SETTING),
        reference_start=read_setting(session, REFERENCE_START_SETTING),
    )
