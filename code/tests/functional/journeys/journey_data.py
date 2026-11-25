# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The journeys' customers, channels and recorded AI answers.

Names carry « parcours témoin », which nothing real uses. A customer message lives in
its channel only, as in the product: the channel serves it on « Analyser maintenant »
and again when the analysis reads it. The AI's answers follow the agents' schemas;
the prioritizer's is built from what it is sent, as the real one is, so it does not
depend on the order the items are sent in.
"""

import json
from datetime import timedelta

import httpx2
from backlog_data import item_estimate, prioritizer_answer
from recorded_claude import REQUEST_ID, FakeClaude, message, text
from story_data import story_content

from backend.domain.enumerations import Source
from backend.repository.tables import utc_now
from backend.sources.source_item import FetchResult, SourceError, SourceItem

SECRET = "functional-journey-secret-of-at-least-32-characters"
THEME = "Suivi des jalons du parcours témoin"

# The first customer: one message, two requests (BRD-103), a name, an email and a company.
AUTHOR = "Jeanne Parcours"
EMAIL = "jeanne.parcours@acme-temoin.fr"
EXPORT_QUOTE = "un export des jalons au format tableur"
REMINDER_QUOTE = "un rappel la veille de chaque jalon"
CONTACT_QUOTE = f"Écrivez-moi à {EMAIL}"
FIRST_TEXT = (
    f"Bonjour, je suis {AUTHOR}, cheffe de projet chez Acme Temoin. Pour nos comités il nous "
    f"faudrait {EXPORT_QUOTE}, et aussi {REMINDER_QUOTE}. Merci beaucoup pour l'outil, "
    f"il nous fait gagner du temps chaque semaine. {CONTACT_QUOTE} si besoin."
)
EXPORT = "Export témoin des jalons en tableur"
REMINDER = "Rappel témoin la veille des jalons"

# The second customer, another company, asking for the same export in other words (BRD-105).
SECOND_QUOTE = "pouvoir sortir nos jalons dans Excel"
SECOND_TEXT = f"Notre direction veut {SECOND_QUOTE} chaque lundi, sans recopier à la main."


def customer_message(ref: str, words: str, *, source=Source.AIRTABLE, **fields) -> SourceItem:
    """A message as its channel gives it, written a minute ago."""
    written = utc_now() - timedelta(minutes=1)
    values = {
        "source": source,
        "source_ref": ref,
        "received_at": written,
        "written_at": written,
        "link": f"https://airtable.com/app-temoin/{ref}",
        "plan": "Pro",
        "role": "Product manager",
        "text": words,
    }
    return SourceItem(**(values | fields))


FIRST = customer_message("rec-parcours-1", FIRST_TEXT, author=AUTHOR, email=EMAIL)
SECOND = customer_message(
    "rec-parcours-2",
    SECOND_TEXT,
    author="Paul Second",
    email="paul@second-temoin.fr",
    role="Dev lead",
)


class Channel:
    """A channel holding the given messages: served as new from any cursor, and again by reference."""

    def __init__(self, items=(), source=Source.AIRTABLE):
        self.items = list(items)
        self.source = source

    def fetch_since(self, cursor):
        return FetchResult(items=self.items, next_cursor="parcours-temoin")

    def fetch_by_refs(self, refs):
        return [item for item in self.items if item.source_ref in refs]


class DownChannel:
    """A channel that cannot be reached at all, as Jira when its site is down."""

    def __init__(self, source=Source.JIRA):
        self.source = source

    def fetch_since(self, cursor):
        raise SourceError(self.source, 503, "Service Unavailable")

    def fetch_by_refs(self, refs):
        raise SourceError(self.source, 503, "Service Unavailable")


# --- the analyst ---------------------------------------------------------------------------


def request(kind: str, title: str, quote: str) -> dict:
    return {"kind": kind, "title": title, "quote": quote}


def analysis(ref: str, requests, summary: str, theme=THEME, sentiment="neutral", urgency="medium"):
    return {
        "ref": ref,
        "summary": summary,
        "sentiment": sentiment,
        "urgency": urgency,
        "language": "fr",
        "themes": [theme],
        "requests": list(requests),
    }


def candidate(title: str, evidence: dict[str, str], *, same=None, theme=THEME, kind="feature"):
    return {
        "kind": kind,
        "title": title,
        "description": f"{title}, demandé par des clients.",
        "theme": theme,
        "evidence": [{"ref": ref, "quote": quote} for ref, quote in evidence.items()],
        "same_as_existing": same,
    }


HIGHLIGHTS = [
    "Deux demandes nouvelles sur le suivi des jalons.",
    "Un export en tableur pour les comités.",
    "Un rappel la veille de chaque jalon.",
]


def analyst_answer(analyses, candidates, theme=THEME, highlights=HIGHLIGHTS) -> dict:
    report = {
        "analyses": list(analyses),
        "themes": [{"name": theme, "description": "Les clients suivent mal leurs jalons."}],
        "candidates": list(candidates),
        "highlights": list(highlights),
    }
    return message([text(json.dumps(report, ensure_ascii=False))])


FIRST_SUMMARY = "Le client veut exporter ses jalons en tableur et être prévenu la veille."


def first_analysis(highlights=HIGHLIGHTS) -> dict:
    """The first customer's message: two requests and a praise, the PO's list as given."""
    return analyst_answer(
        [
            analysis(
                "F01",
                [
                    request("feature", EXPORT, EXPORT_QUOTE),
                    request("improvement", REMINDER, REMINDER_QUOTE),
                    request("praise", "Gain de temps témoin", "il nous fait gagner du temps"),
                ],
                FIRST_SUMMARY,
                sentiment="positive",
            )
        ],
        [candidate(EXPORT, {"F01": EXPORT_QUOTE}), candidate(REMINDER, {"F01": REMINDER_QUOTE})],
        highlights=highlights,
    )


FIRST_ANALYSIS = first_analysis()


def second_analysis(theme=THEME, same=EXPORT, highlights=HIGHLIGHTS) -> dict:
    """The second customer's message: the export again, named by the existing item's title."""
    title = "Export Excel des jalons"
    return analyst_answer(
        [analysis("F01", [request("feature", title, SECOND_QUOTE)], "Veut ses jalons.", theme)],
        [candidate(title, {"F01": SECOND_QUOTE}, same=same, theme=theme)],
        theme=theme,
        highlights=highlights,
    )


# --- the prioritizer -----------------------------------------------------------------------


class EstimatingClaude(FakeClaude):
    """The prioritizer: each item it is sent gets the estimate written for its title."""

    def __init__(self, estimates: dict[str, dict]):
        super().__init__()
        self.estimates = estimates

    def sent_items(self, call: int = 0) -> list[dict]:
        content = json.loads(self.requests[call].content)["messages"][0]["content"]
        return json.loads(content)["items"]

    def handler(self, request):
        self.requests.append(request)
        items = self.sent_items(len(self.requests) - 1)
        answer = prioritizer_answer(
            *(item_estimate(item["ref"], **self.estimates[item["title"]]) for item in items)
        )
        return httpx2.Response(200, json=answer, headers={"request-id": REQUEST_ID})


def estimate(reach, impact, confidence, effort, moscow="should") -> dict:
    """What the prioritizer answers for one item; each input comes with its rationale."""
    return {
        "reach": reach,
        "impact": impact,
        "confidence": confidence,
        "effort": effort,
        "moscow": moscow,
        "moscow_rationale": "Sert l'objectif du trimestre sur le suivi des projets.",
    }


EXPORT_ESTIMATE = estimate(400, 2, 0.8, 8)  # score 80.0
REMINDER_ESTIMATE = estimate(300, 1, 0.8, 5)  # score 48.0


def two_new_requests(product, export=EXPORT_ESTIMATE, reminder=REMINDER_ESTIMATE) -> dict:
    """The first customer's message analysed, then « Prioriser maintenant »; the two rows by title."""
    product(FakeClaude(FIRST_ANALYSIS), [Channel([FIRST])]).post("/commands/analyse-now")
    prioritizer = EstimatingClaude({EXPORT: export, REMINDER: reminder})
    result = product(prioritizer).post("/commands/prioritise-now")
    assert result.status_code == 200, result.text
    backlog = product().get("/backlog").json()
    return {title: backlog_item(backlog, title) for title in (EXPORT, REMINDER)}


# --- the writer ----------------------------------------------------------------------------


def story_answer(**fields) -> dict:
    return message([text(json.dumps(story_content(**fields), ensure_ascii=False))])


TWO_SLICES = [
    {"title": "Export des jalons du projet", "summary": "Un projet à la fois, en tableur."},
    {"title": "Export de tous les jalons", "summary": "Tous les projets, en un fichier."},
]


# --- reading the product -------------------------------------------------------------------


def backlog_item(view: dict, title: str) -> dict:
    """The one backlog row with this title."""
    [item] = [item for item in view["items"] if item["title"] == title]
    return item


def shown_feedback(client, ref: str) -> dict:
    """The one feedback of the inbox with this reference."""
    rows = client.get("/feedbacks", params={"limit": 500}).json()
    [feedback] = [row for row in rows if row["source_ref"] == ref]
    return feedback


def stream_events(response) -> list[tuple[str, dict]]:
    """The events of the assistant's `text/event-stream` answer, as the drawer reads them."""
    events = []
    for chunk in response.text.split("\n\n"):
        fields = dict(
            line.split(": ", 1) for line in chunk.splitlines() if not line.startswith(":")
        )
        if "event" in fields:
            events.append((fields["event"], json.loads(fields["data"])))
    return events
