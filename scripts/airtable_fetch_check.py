# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Read check for the Airtable source: list comments created after a cursor.

Same query the pipeline's Airtable source will run each scheduler run:
filterByFormula on created_time, sorted ascending, paged. Prints references
and derived fields only, never the comment text in full.
Run from v2/: python3 -I scripts/airtable_fetch_check.py [ISO cursor]
"""

from __future__ import annotations

import json
import pathlib
import sys
import urllib.parse
import urllib.request

API = "https://api.airtable.com/v0"
ENV_FILE = pathlib.Path("private/.env")


def load_env(path: pathlib.Path) -> dict[str, str]:
    """Read KEY=VALUE lines from an env file; blanks and comments are ignored."""
    env: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if "=" in line:
            key, value = line.split("=", 1)
            env[key.strip()] = value.strip()
    return env


def fetch_since(token: str, base_id: str, table: str, cursor_iso: str | None) -> list[dict]:
    """Records with created_time > cursor, oldest first. Pages through offsets."""
    records: list[dict] = []
    params: dict[str, str] = {
        "pageSize": "100",
        "sort[0][field]": "created_time",
        "sort[0][direction]": "asc",
    }
    if cursor_iso:
        params["filterByFormula"] = f"IS_AFTER({{created_time}}, '{cursor_iso}')"
    offset: str | None = None
    while True:
        query = dict(params, **({"offset": offset} if offset else {}))
        url = f"{API}/{base_id}/{urllib.parse.quote(table)}?{urllib.parse.urlencode(query)}"
        request = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
        with urllib.request.urlopen(request, timeout=30) as response:
            page = json.load(response)
        records.extend(page["records"])
        offset = page.get("offset")
        if not offset:
            return records


def main() -> None:
    """Print references and derived fields of the records after the cursor, never the text."""
    env = load_env(ENV_FILE)
    cursor = sys.argv[1] if len(sys.argv) > 1 else None
    table = env.get("AIRTABLE_TABLE", "comments")
    records = fetch_since(env["AIRTABLE_TOKEN"], env["AIRTABLE_BASE_ID"], table, cursor)
    print(f"{len(records)} record(s) after cursor {cursor or '(none)'}")
    for record in records:
        fields = record["fields"]
        created = fields.get("created_time", "?")[:19]
        print(
            f"  {record['id']}  {created}  plan={fields.get('plan', '-'):<10} "
            f"area={fields.get('area', '-'):<17} nps={fields.get('nps_score', '-')}  "
            f"comment={len(fields.get('comment', ''))} chars"
        )
    if records:
        print("next cursor:", records[-1]["fields"]["created_time"])


if __name__ == "__main__":
    main()
