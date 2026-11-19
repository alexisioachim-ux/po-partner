# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""One-off bootstrap of the Airtable source "comments".

Creates the fields the pipeline expects and a few sample records, through the
Airtable Web API. Idempotent: existing fields are kept, nothing is deleted.
Run from v2/: python3 -I code/scripts/airtable_bootstrap.py
Reads AIRTABLE_TOKEN, AIRTABLE_BASE_ID, AIRTABLE_TABLE from private/.env (never printed).
"""

from __future__ import annotations

import json
import pathlib
import sys
import urllib.error
import urllib.request

API = "https://api.airtable.com/v0"
ENV_FILE = pathlib.Path("private/.env")


def choices(*names: str) -> dict:
    """Options of an Airtable single-select field."""
    return {"choices": [{"name": name} for name in names]}


FIELDS = [
    {
        "name": "email",
        "type": "email",
        "description": "Optional. Hashed into a pseudonymous customer key by the pipeline, "
        "never stored in clear.",
    },
    {"name": "plan", "type": "singleSelect", "options": choices("Free", "Pro", "Enterprise")},
    {
        "name": "role",
        "type": "singleSelect",
        "options": choices("Product manager", "Dev lead", "Designer", "Agency owner", "Other"),
    },
    {
        "name": "area",
        "type": "singleSelect",
        "options": choices(
            "Tableau",
            "Gantt / planning",
            "Intégrations",
            "Mobile",
            "Notifications",
            "Permissions",
            "Export",
            "Performance",
            "Autre",
        ),
    },
    {"name": "nps_score", "type": "number", "options": {"precision": 0}, "description": "0 to 10"},
    {"name": "comment", "type": "multilineText", "description": "The feedback itself, free text."},
    {"name": "created_time", "type": "createdTime"},
    {
        "name": "written_on",
        "type": "date",
        "options": {"dateFormat": {"name": "iso", "format": "YYYY-MM-DD"}},
        "description": "Optional, not on the form. The date the customer wrote the feedback "
        "when it was written before reaching this table (the demo dataset); empty on a "
        "form submission, whose arrival time applies.",
    },
]

SAMPLE_RECORDS = [
    {
        "author_name": "Léa",
        "plan": "Pro",
        "role": "Product manager",
        "area": "Gantt / planning",
        "nps_score": 7,
        "comment": "Il nous manque une vue Gantt pour voir les dépendances entre tâches. "
        "On exporte vers un autre outil chaque semaine, c'est pénible.",
    },
    {
        "author_name": "Karim",
        "plan": "Enterprise",
        "role": "Dev lead",
        "area": "Permissions",
        "nps_score": 4,
        "comment": "Impossible de restreindre l'accès par projet. Tout le monde voit tout, "
        "c'est bloquant pour nos clients, on envisage de partir.",
    },
    {
        "author_name": "Sophie",
        "plan": "Free",
        "role": "Designer",
        "area": "Export",
        "nps_score": 8,
        "comment": "Super outil ! Juste un export PDF du tableau serait top pour nos revues.",
    },
    {
        "author_name": "Marc",
        "plan": "Pro",
        "role": "Agency owner",
        "area": "Performance",
        "nps_score": 5,
        "comment": "Le tableau met 10 secondes à charger quand on a plus de 300 cartes. "
        "Ça arrive tous les matins.",
    },
    {
        "author_name": "Inès",
        "plan": "Pro",
        "role": "Product manager",
        "area": "Notifications",
        "nps_score": 6,
        "comment": "Trop de notifications, je reçois un mail à chaque commentaire. "
        "Comment on règle ça ?",
    },
]


def load_env(path: pathlib.Path) -> dict[str, str]:
    """Read KEY=VALUE lines from an env file; blanks and comments are ignored."""
    env: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if "=" in line:
            key, value = line.split("=", 1)
            env[key.strip()] = value.strip()
    return env


def call(method: str, url: str, token: str, body: dict | None = None) -> dict:
    """Call the Airtable API and return its JSON; exit with the API message on an HTTP error."""
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    request = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        detail = error.read().decode(errors="replace")
        safe_url = url.replace(token, "***")
        raise SystemExit(f"{method} {safe_url} -> {error.code}: {detail}") from None


def main() -> None:
    """Create the missing fields, then the sample records if the table is empty."""
    env = load_env(ENV_FILE)
    token = env["AIRTABLE_TOKEN"]
    base_id = env["AIRTABLE_BASE_ID"]
    table_name = env.get("AIRTABLE_TABLE", "comments")

    schema = call("GET", f"{API}/meta/bases/{base_id}/tables", token)
    table = next(t for t in schema["tables"] if t["name"] == table_name)
    existing = {f["name"]: f for f in table["fields"]}
    primary = next(f for f in table["fields"] if f["id"] == table["primaryFieldId"])
    print(f"table {table_name}: {len(existing)} fields, primary = {primary['name']}")

    if primary["name"] != "author_name":
        fields_url = f"{API}/meta/bases/{base_id}/tables/{table['id']}/fields"
        rename = {"name": "author_name", "description": "Optional first name shown on the form."}
        call("PATCH", f"{fields_url}/{primary['id']}", token, rename)
        print("primary field renamed to author_name")

    for field in FIELDS:
        if field["name"] in existing:
            print(f"keep   {field['name']}")
            continue
        call("POST", f"{API}/meta/bases/{base_id}/tables/{table['id']}/fields", token, field)
        print(f"create {field['name']} ({field['type']})")

    records = call("GET", f"{API}/{base_id}/{table_name}?maxRecords=1", token)["records"]
    if records:
        print("records already present, no sample inserted")
        return
    payload = {"records": [{"fields": record} for record in SAMPLE_RECORDS]}
    call("POST", f"{API}/{base_id}/{table_name}", token, payload)
    print(f"inserted {len(SAMPLE_RECORDS)} sample records")


if __name__ == "__main__":
    if not ENV_FILE.exists():
        sys.exit("missing v2/private/.env (copy .env.example there)")
    main()
