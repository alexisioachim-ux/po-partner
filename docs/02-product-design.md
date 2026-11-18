# 02 · Product design

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

## Persona

**Camille, Product Owner at Taskflow**, a fictional project-management SaaS (~2 000 paying teams, plans Free / Pro / Enterprise). One PO for two squads, about 40 story points per two-week sprint. Feedback arrives through three channels:

| Channel | Volume | Shape |
| --- | --- | --- |
| Emails to support@ and to Camille directly | ~15 / week | long, mixed, often several requests in one mail |
| Support tickets (Zendesk-like) | ~20 / week | short, tagged by support, bugs mixed with requests |
| In-app comments and NPS verbatims | ~15 / week | one-liners, emotional, sometimes praise |

Jobs to be done:
1. **Know what customers are saying** without reading everything: what is new, what is growing, who says it.
2. **Decide what goes into the next sprint and defend the decision** to the CEO, the sales lead and the squads.
3. **Hand the squads stories they can start** without a second round of questions.

Pains today: Camille reads everything on Monday morning (3 h), keeps a spreadsheet of requests nobody trusts, re-argues the same priorities every sprint, writes stories late on Thursday.

## The workflow (what the product is)

```
   Inbox                    Backlog                   Stories                 Assistant
   ─────                    ───────                   ───────                 ─────────
   feedbacks arrive   →     candidates scored    →    stories written    ←→   "why?", "what if?",
   analysed, themed         RICE + MoSCoW             AC + complexity         "prepare sprint 12"
   requests extracted       justified, editable       editable, exportable
```

The PO moves left to right once a week and jumps back whenever something new arrives. The assistant is available on every screen and can trigger any step.

## Screens

French labels (jury-facing). One layout: left nav, main area, assistant drawer on the right.

### 1. Boîte de réception (Inbox)
- List of feedbacks; filters by channel / segment / period / status (nouveau, analysé).
- Each row: channel icon, customer segment, date, one-line summary, sentiment, urgency, extracted request chips.
- Right panel **Motifs récurrents**: themes with count, trend arrow (nouveau / en hausse / stable), segments; click → filtered list.
- Button **Analyser les nouveaux feedbacks** (runs `analyst` on status = nouveau). Shows progress, then the cost and latency of the run.
- **Points saillants**: 3–5 bullets written by the analyst for a 30-second read.

### 2. Backlog
- Table of feature candidates: title, theme, evidence (nb feedbacks, segments), Reach, Impact, Confidence, Effort, **score RICE**, MoSCoW chip, status.
- Sorted by score. Expand a row → **Pourquoi ?**: the rationale for each RICE input, the MoSCoW rationale, risks, dependencies, customer quotes.
- Inline edit of any RICE input by the PO → score and rank update instantly (code, no LLM). Edited values are marked **ajusté par le PO** and locked for future runs.
- Button **Prioriser** (runs `prioritizer` on unscored candidates; **Re-prioriser** on all).
- Header card **Recommandation pour le sprint**: narrative recommendation + trade-offs + capacity bar ("Must = 34 / 40 points").
- Card **Contexte produit** (quarter goals, capacity, constraints): editable text, fed to the prioritizer.

### 3. User stories
- For a feature: the story card (Titre · En tant que / Je veux / Afin de), acceptance criteria as a Gherkin checklist, complexity (T-shirt + points) with rationale, assumptions, open questions, INVEST check, split suggestion if L/XL.
- Buttons **Rédiger la story** and **Régénérer avec une consigne** (free text: "mobile seulement", "découpe en deux").
- Edit in place; **Copier en Markdown** (Jira/Linear-ready). Versions kept.

### 4. Assistant (drawer, everywhere)
- Streaming chat. Suggested prompts: "Qu'est-ce qui remonte le plus cette semaine ?", "Pourquoi la vue Gantt passe devant l'intégration Slack ?", "Prépare le sprint 12 avec 40 points", "Rédige la story pour les permissions par projet".
- Tools: read feedbacks / themes / backlog, run analysis, run prioritisation, write a story, update a feature (PO override by chat). Each tool call is shown as a step line ("Analyse de 5 feedbacks…").

### Human-in-the-loop rules
- The agent proposes; the PO disposes. Every number has a rationale; every rationale sits next to its number.
- PO edits win over agent estimates and survive re-runs (the prioritizer receives them as locked constraints).
- Nothing leaves the product automatically (no auto-push to Jira/Linear).

## Demo script (10 minutes, on the deployed URL)

| Min | Beat | What the jury sees |
| --- | --- | --- |
| 0–1 | "Lundi matin, Camille a 60 feedbacks" | Inbox already analysed; themes panel; highlights. Name the three channels. |
| 1–3 | Five new feedbacks arrive | n8n webhook (or **Simuler l'arrivée**) → **Analyser** → in ~15 s: requests extracted, one theme turns "en hausse", one duplicate merged. Show the cost of the run. |
| 3–5 | The backlog | **Prioriser** on the new candidates → ranked table. Open **Pourquoi ?** on the top item. Show the loud-minority trap: one Enterprise customer vs fifteen Pro users. |
| 5–6 | The PO disagrees | Edit Effort from 4 to 8 weeks → instant re-rank, "ajusté par le PO". |
| 6–8 | The story | **Rédiger la story** on the top item → story, AC, complexity, open questions. Regenerate with "découpe en deux". Copy as Markdown. |
| 8–10 | The assistant | "Pourquoi A passe devant B ?" → explanation from stored rationales. "Prépare le sprint 12 avec 40 points" → the assistant calls tools and proposes a sprint. Cherry on the cake here if we have one. |

Fallbacks for a live incident: the five new feedbacks are also pre-analysed in a hidden state; every run is stored, so any screen renders from the database without calling the API.

## Dataset design (we build it, and the jury knows it)

Generated by Claude from this design with a seed script, then **reviewed and edited by hand**, committed as JSON. No live generation.

- **60 feedbacks** over 4 weeks, in French, three channels (20 / 20 / 20), realistic names and companies, 5 segments (Free, Pro, Enterprise; roles PM, dev lead, designer, agency owner).
- **8 underlying themes** with planted structure:
  - Vue Gantt / planning (most asked, Pro, growing) · Intégration Slack (many, stable) · Permissions par projet (Enterprise, loud, few) · Mode hors-ligne mobile (new in week 4) · Export CSV/PDF (steady, Free) · Lenteur du tableau (bug cluster, urgent) · Notifications trop nombreuses (irritant across channels) · Suivi du temps (niche).
  - Traps: duplicates in different wording; one email carrying three requests; praise and questions as noise; one Enterprise customer threatening churn (loud minority); a theme that only appears in week 4 (trend).
- **10 existing backlog items** so the prioritizer merges new candidates with old ones and detects "déjà au backlog".
- **`product-context.md`**: Taskflow's quarter goals (reduce Pro churn, win two Enterprise deals), capacity (40 points / sprint, mapping points ↔ person-weeks), constraints (mobile team is one developer), RICE scales (reach = teams per quarter; impact 0.25–3; confidence 50 / 80 / 100 %; effort in person-weeks), two reference stories (an "S" and an "L") to anchor complexity.
