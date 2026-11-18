# 07 · Cherry on the cake — shortlist (decide last)

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

To be chosen once the core is defined and the build plan is accepted. Grid: 1 (low) to 5 (high).

| Option | Jury wow | PO value | Fit with the story | Build hours | Demo risk | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| **A. Privacy gate.** Raw emails pass through an EU-hosted model (Scaleway Generative APIs) that scrubs PII before Claude sees them; the Inbox shows an "anonymisé" badge | 4 | 3 | 5 — Thiga's clients are French enterprises; the RGPD question is guaranteed in Q&A | 2–3 | 2 | one extra HTTP call in `ingest/normalize.py`; a toggle in product context; no UI beyond a badge |
| **B. Voice chat** with the assistant (Gemini Live or Grok voice) | 5 | 2 | 2 — a PO rarely talks to a backlog | 3–5 | 4 — mic, latency, room noise | impressive for 60 seconds; fragile; pulls attention away from the PO story |
| **C. Push stories to Linear / Jira** (MCP connector or n8n node), with approval | 3 | 5 | 4 — closes the loop "hand the squads stories" | 2–3 | 2 | needs a Linear / Jira sandbox; an MCP connector in the assistant is a nice "latest tech" beat |
| **D. What-if prioritisation.** Sliders on RICE weights and capacity, live re-rank, saved "scénarios" | 3 | 4 | 5 — pure PO thinking; shows judgment vs arithmetic | 1–2 | 1 | no LLM; cheap; strong in Q&A ("et si le CEO insiste sur l'Enterprise ?") |
| **E. Weekly digest** email / Slack from n8n + analyst ("3 nouveaux motifs cette semaine") | 2 | 4 | 3 | 1–2 | 2 | easy; less visible in a live demo |
| **F. "Comment on contrôle l'IA" page.** The eval report rendered in the portal | 2 | 2 | 4 — approach 20 % | 1 | 1 | could live in the documentation instead |

Preliminary read, to discuss at the end: A or D fit the story best. A answers the privacy question a French enterprise jury will ask; D costs about an hour and strengthens the "judgment vs arithmetic" message. B is the biggest wow and the biggest risk. C is the most useful for a real PO.
