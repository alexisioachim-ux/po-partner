# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""A small test scenario for the trade-offs (BRD-211): four new form submissions in Airtable.

Three new customers ask for the Gantt view (broad demand, 13 points) and one
Enterprise customer, already looking at other tools, reports the slowness of
large boards (a strategic account, 5 points): both cannot fit in what the next
sprint has left. The pipeline does the rest on its own: ingest, analysis,
prioritization. Whether a trade-off comes out is the prioritizer's judgement.

Prints the records; sends them only with --push. Run from v2/:
python3 code/scripts/airtable_scenario.py [--push]
Reads AIRTABLE_TOKEN, AIRTABLE_BASE_ID, AIRTABLE_TABLE from private/.env (never printed).
"""

from __future__ import annotations

import sys

from airtable_bootstrap import API, ENV_FILE, call, load_env

RECORDS = [
    {
        "author_name": "Hugo",
        "email": "hugo.scenario@example.com",
        "plan": "Pro",
        "role": "Product manager",
        "area": "Gantt / planning",
        "nps_score": 6,
        "comment": "On planifie nos lancements sur trois mois et sans vue Gantt on ne voit pas "
        "quelle tâche bloque l'autre. On tient un planning à part dans un tableur, toujours en "
        "retard sur Taskflow.",
    },
    {
        "author_name": "Chloé",
        "email": "chloe.scenario@example.com",
        "plan": "Pro",
        "role": "Agency owner",
        "area": "Gantt / planning",
        "nps_score": 7,
        "comment": "Nos clients nous demandent un rétroplanning. Une vue Gantt avec les "
        "dépendances nous éviterait de refaire le planning dans un autre outil chaque semaine.",
    },
    {
        "author_name": "Thomas",
        "email": "thomas.scenario@example.com",
        "plan": "Free",
        "role": "Dev lead",
        "area": "Gantt / planning",
        "nps_score": 7,
        "comment": "Une vue chronologique des tâches avec leurs dépendances, c'est la seule chose "
        "qui me manque pour proposer Taskflow à toute l'équipe.",
    },
    {
        "author_name": "Nadia",
        "email": "nadia.scenario@example.com",
        "plan": "Enterprise",
        "role": "Product manager",
        "area": "Performance",
        "nps_score": 3,
        "comment": "Depuis que nos tableaux dépassent 2 000 cartes, chaque ouverture prend plus "
        "de dix secondes. Nos équipes perdent patience et la direction nous demande d'étudier "
        "d'autres outils d'ici la fin du trimestre.",
    },
]


def main(push: bool) -> None:
    """Print the scenario; with `push`, add it to the Airtable table as new submissions."""
    for record in RECORDS:
        print(
            f"- {record['author_name']} ({record['plan']}, {record['area']}): {record['comment']}"
        )
    if not push:
        print("dry run: nothing sent (add --push to send)")
        return
    env = load_env(ENV_FILE)
    table_name = env.get("AIRTABLE_TABLE", "comments")
    payload = {"records": [{"fields": record} for record in RECORDS]}
    created = call(
        "POST", f"{API}/{env['AIRTABLE_BASE_ID']}/{table_name}", env["AIRTABLE_TOKEN"], payload
    )
    print(f"sent {len(created['records'])} records")


if __name__ == "__main__":
    if not ENV_FILE.exists():
        sys.exit("missing v2/private/.env (copy .env.example there)")
    main(push="--push" in sys.argv[1:])
