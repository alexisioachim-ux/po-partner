# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The demo's past weeks: feedbacks written from late October to mid-November (BRD-402, BRD-404).

Delivered through the live channels, never loaded into the product: form entries
in Airtable carrying their `written_on` date, and mails put in the Gmail inbox
with their original `Date` (IMAP APPEND, marked read, dated in the past, so they
sit in the mailbox where they would have arrived). Jira is left out: its
tickets could only come from the owner's account or from new customer accounts.

The story they tell, by ISO week (W44 = 26 Oct, W45 = 2 Nov, W46 = 9 Nov):
- the Gantt view and the slowness of large boards were asked for before the last
  two weeks and more since: rising;
- complaints about notifications came after the mobile push notifications
  (sprint 10) and stopped with the daily digest (sprint 11): declining;
- access rights, reminders, label filter, project duplication: a steady trickle;
- an in-app chat and time tracking, asked by a few, off the product's path;
- praise and a question, as noise (BRD-403).

Prints the feedbacks; sends them only with --push. Run from v2/:
python3 code/scripts/demo_history.py [--push]
Reads AIRTABLE_*, GMAIL_ADDRESS, GMAIL_APP_PASSWORD, GMAIL_SUBJECT_FILTER from
private/.env (never printed).
"""

from __future__ import annotations

import imaplib
import sys
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import format_datetime, make_msgid

from airtable_bootstrap import API, ENV_FILE, call, load_env

PARIS = timezone(timedelta(hours=1))  # winter time from 25 October 2026
AIRTABLE_BATCH = 10  # the Web API's limit per request

FORM_ENTRIES = [
    {
        "written_on": "2026-10-27",
        "author_name": "Mathilde",
        "email": "mathilde.roux@example.com",
        "plan": "Pro",
        "role": "Product manager",
        "area": "Gantt / planning",
        "nps_score": 7,
        "comment": "On prépare la feuille de route du premier trimestre et j'aimerais voir nos "
        "tâches sur une frise, avec ce qui dépend de quoi. Aujourd'hui je refais tout dans un "
        "tableur à côté de Taskflow.",
    },
    {
        "written_on": "2026-10-29",
        "author_name": "Léa",
        "email": "lea.girard@example.com",
        "plan": "Free",
        "role": "Designer",
        "area": "Tableau",
        "nps_score": 9,
        "comment": "La nouvelle vue Calendrier est exactement ce qu'il nous fallait : on voit "
        "enfin les échéances de la semaine d'un coup d'œil. Merci !",
    },
    {
        "written_on": "2026-10-30",
        "author_name": "Sarah",
        "email": "sarah.benali@example.com",
        "plan": "Pro",
        "role": "Agency owner",
        "area": "Autre",
        "nps_score": 6,
        "comment": "Je crée chaque mois les mêmes projets pour nos clients récurrents, avec les "
        "mêmes listes de tâches. Pouvoir repartir d'un projet existant m'éviterait une heure de "
        "saisie à chaque fois.",
    },
    {
        "written_on": "2026-11-03",
        "author_name": "Kevin",
        "email": "kevin.morel@example.com",
        "plan": "Pro",
        "role": "Dev lead",
        "area": "Notifications",
        "nps_score": 5,
        "comment": "Depuis l'arrivée des notifications push, mon téléphone vibre à chaque "
        "commentaire et à chaque carte déplacée. J'ai fini par tout couper, du coup je rate les "
        "vraies urgences.",
    },
    {
        "written_on": "2026-11-04",
        "author_name": "Julien",
        "email": "julien.faure@example.com",
        "plan": "Pro",
        "role": "Agency owner",
        "area": "Autre",
        "nps_score": 6,
        "comment": "Nous facturons nos clients au temps passé. Il nous faudrait un suivi du temps "
        "directement sur les tâches, avec un export par client, pour ne plus jongler avec un "
        "deuxième outil.",
    },
    {
        "written_on": "2026-11-05",
        "author_name": "Pauline",
        "email": "pauline.chevalier@example.com",
        "plan": "Enterprise",
        "role": "Product manager",
        "area": "Permissions",
        "nps_score": 4,
        "comment": "Nos prestataires externes voient tous nos projets dès qu'on les invite. Il "
        "faut pouvoir limiter un invité à un seul projet : notre service juridique bloque leur "
        "accès tant que ce n'est pas possible.",
    },
    {
        "written_on": "2026-11-06",
        "author_name": "Romain",
        "email": "romain.lucas@example.com",
        "plan": "Free",
        "role": "Dev lead",
        "area": "Gantt / planning",
        "nps_score": 7,
        "comment": "Sans lien entre les tâches, impossible de voir l'effet d'un retard sur la "
        "suite du projet. Une vue Gantt avec les dépendances serait idéale.",
    },
    {
        "written_on": "2026-11-09",
        "author_name": "Nicolas",
        "email": "nicolas.perrin@example.com",
        "plan": "Pro",
        "role": "Product manager",
        "area": "Notifications",
        "nps_score": 6,
        "comment": "On reçoit une notification pour chaque petite modification. Un résumé une "
        "fois par jour suffirait largement.",
    },
    {
        "written_on": "2026-11-10",
        "author_name": "Yasmine",
        "email": "yasmine.henry@example.com",
        "plan": "Pro",
        "role": "Designer",
        "area": "Tableau",
        "nps_score": 7,
        "comment": "Avec toutes nos étiquettes de couleur, j'aimerais n'afficher que les cartes "
        "« urgent » ou « client » dans le tableau. Pour l'instant je dois tout parcourir à l'œil.",
    },
    {
        "written_on": "2026-11-12",
        "author_name": "Olivier",
        "email": "olivier.blanc@example.com",
        "plan": "Enterprise",
        "role": "Dev lead",
        "area": "Notifications",
        "nps_score": 6,
        "comment": "Les rappels d'échéance arrivent une heure avant : c'est trop tard pour "
        "réorganiser la journée. La veille au soir serait bien plus utile.",
    },
    {
        "written_on": "2026-11-13",
        "author_name": "Damien",
        "email": "damien.robert@example.com",
        "plan": "Pro",
        "role": "Product manager",
        "area": "Notifications",
        "nps_score": 9,
        "comment": "Le résumé quotidien des notifications est parfait : toute l'équipe a "
        "réactivé les notifications.",
    },
]

MAILS = [
    {
        "date": datetime(2026, 10, 28, 10, 12, tzinfo=PARIS),
        "sender": ("Bruno Lefèvre", "bruno.lefevre@example.com"),
        "subject": "tableau très lent",
        "body": "Bonjour,\n\nDepuis quelques jours, notre tableau principal (environ 1 500 "
        "cartes) met près de huit secondes à s'afficher, et c'est pire le lundi matin quand "
        "toute l'équipe se connecte. Est-ce un problème connu ?\n\nBonne journée,\nBruno",
    },
    {
        "date": datetime(2026, 10, 30, 16, 40, tzinfo=PARIS),
        "sender": ("Antoine Mercier", "antoine.mercier@example.com"),
        "subject": "discuter sans quitter l'outil",
        "body": "Bonjour,\n\nNos échanges sur les tâches partent dans tous les sens : "
        "commentaires, Slack, mails. Une messagerie intégrée à Taskflow, avec une conversation "
        "par projet, nous ferait gagner beaucoup de temps.\n\nCordialement,\nAntoine",
    },
    {
        "date": datetime(2026, 11, 4, 9, 5, tzinfo=PARIS),
        "sender": ("Élodie Garnier", "elodie.garnier@example.com"),
        "subject": "trop de notifications",
        "body": "Bonjour,\n\nL'équipe reçoit plusieurs dizaines de notifications par jour, dont "
        "la plupart ne la concernent pas. Peut-on choisir ce qui déclenche une notification ? "
        "Sinon nous allons tout désactiver.\n\nMerci,\nÉlodie",
    },
    {
        "date": datetime(2026, 11, 6, 14, 30, tzinfo=PARIS),
        "sender": ("Hélène Bonnet", "helene.bonnet@example.com"),
        "subject": "un fil de discussion par projet ?",
        "body": "Bonjour,\n\nSerait-il possible d'avoir un fil de discussion par projet dans "
        "Taskflow ? Nous arrêterions de chercher les décisions dans nos mails.\n\nHélène",
    },
    {
        "date": datetime(2026, 11, 7, 11, 20, tzinfo=PARIS),
        "sender": ("Marion Dupuis", "marion.dupuis@example.com"),
        "subject": "question sur l'archivage",
        "body": "Bonjour,\n\nQuand j'archive un projet, ses tâches restent-elles visibles dans "
        "la recherche ? Je préfère vérifier avant d'archiver nos projets de l'an dernier.\n\n"
        "Merci d'avance,\nMarion",
    },
    {
        "date": datetime(2026, 11, 10, 8, 50, tzinfo=PARIS),
        "sender": ("Julien Faure", "julien.faure@example.com"),
        "subject": "planning et accès de nos clients",
        "body": "Bonjour,\n\nDeux points pour notre agence. Nos clients voient tous nos projets "
        "dès qu'on les invite : il faudrait limiter chacun au sien. Et pour nos rétroplannings, "
        "une vue Gantt avec les dépendances nous éviterait de tout refaire dans un tableur "
        "chaque semaine.\n\nJulien",
    },
    {
        "date": datetime(2026, 11, 12, 17, 15, tzinfo=PARIS),
        "sender": ("Agnès Roussel", "agnes.roussel@example.com"),
        "subject": "suivi des heures",
        "body": "Bonjour,\n\nNous aimerions saisir le temps passé sur chaque tâche et sortir un "
        "récapitulatif mensuel par client pour la facturation. Est-ce prévu ?\n\nBien à vous,\n"
        "Agnès",
    },
]


def print_dataset() -> None:
    """One line per feedback, oldest first."""
    lines = [(entry["written_on"], "form", entry["comment"]) for entry in FORM_ENTRIES]
    lines += [(mail["date"].date().isoformat(), "mail", mail["subject"]) for mail in MAILS]
    for day, channel, text in sorted(lines):
        print(f"- {day} {channel}: {text[:90]}")
    print(f"{len(FORM_ENTRIES)} form entries, {len(MAILS)} mails")


def push_form_entries(env: dict[str, str]) -> int:
    """Add the entries to the Airtable table, ten per request."""
    url = f"{API}/{env['AIRTABLE_BASE_ID']}/{env.get('AIRTABLE_TABLE', 'comments')}"
    created = 0
    for start in range(0, len(FORM_ENTRIES), AIRTABLE_BATCH):
        batch = FORM_ENTRIES[start : start + AIRTABLE_BATCH]
        answer = call(
            "POST", url, env["AIRTABLE_TOKEN"], {"records": [{"fields": e} for e in batch]}
        )
        created += len(answer["records"])
    return created


def push_mails(env: dict[str, str]) -> int:
    """Put the mails in the inbox with their original date, marked read."""
    imap = imaplib.IMAP4_SSL("imap.gmail.com", 993)
    try:
        imap.login(env["GMAIL_ADDRESS"], env["GMAIL_APP_PASSWORD"])
        for mail in MAILS:
            message = EmailMessage()
            name, address = mail["sender"]
            message["From"] = f"{name} <{address}>"
            message["To"] = env["GMAIL_ADDRESS"]
            message["Subject"] = f"{env['GMAIL_SUBJECT_FILTER']} — {mail['subject']}"
            message["Date"] = format_datetime(mail["date"])
            message["Message-ID"] = make_msgid(domain="example.com")
            message.set_content(mail["body"])
            status, _ = imap.append(
                "INBOX", r"(\Seen)", imaplib.Time2Internaldate(mail["date"]), message.as_bytes()
            )
            if status != "OK":
                raise SystemExit(f"append refused for « {mail['subject']} »")
    finally:
        imap.logout()
    return len(MAILS)


def main(push: bool) -> None:
    """Print the dataset; with `push`, send it through Airtable and Gmail."""
    print_dataset()
    if not push:
        print("dry run: nothing sent (add --push to send)")
        return
    env = load_env(ENV_FILE)
    print(f"Airtable: {push_form_entries(env)} entries added")
    print(f"Gmail: {push_mails(env)} mails added to the inbox")


if __name__ == "__main__":
    main("--push" in sys.argv[1:])
