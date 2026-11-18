# 04 · Agents

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Four agents. Three are single structured calls (specialists); one is a tool-using chat (assistant). Each specialist has a contract: inputs, output schema, model and effort, prompt principles, guardrails, tests.

Shared rules for every prompt:
- Role and the PO's goal in two sentences; the product context arrives as a separate, cached system block.
- Scales and vocabularies are defined in the prompt (RICE scales, MoSCoW meanings, T-shirt ↔ points mapping) so numbers are comparable across runs.
- "Quote the customer": every extracted request or rationale cites evidence (feedback ids, short verbatim).
- French for user-facing text fields; identifiers and enums in English.
- Prompts are written as guidance with intent, not as checklists of don'ts; current models follow intent better than rules.

---

## `analyst` · Comprendre

**Mission.** Turn a batch of raw feedbacks into per-feedback analyses, themes with a trend, merged feature candidates, and a 30-second summary for the PO.

**Input.** User message with: the batch (`id, channel, segment, company, received_at, text`), the current theme vocabulary (names + descriptions, may be empty), prior theme counts per week, existing feature titles (for `same_as_existing` hints), the reference date. System: `prompt.md` + product context.

**Output schema.**
```python
class ExtractedRequest(BaseModel):
    title: str                          # normalised, short, French ("Vue Gantt du projet")
    description: str
    quote: str                          # verbatim excerpt
    kind: Literal["feature", "improvement", "bug", "question", "praise", "other"]

class FeedbackAnalysis(BaseModel):
    feedback_id: str
    summary: str                        # one line
    sentiment: Literal["negative", "neutral", "positive"]
    urgency: Literal["low", "medium", "high"]
    themes: list[str]
    requests: list[ExtractedRequest]

class Theme(BaseModel):
    name: str
    description: str
    feedback_ids: list[str]
    trend: Literal["new", "rising", "stable", "declining"]
    trend_rationale: str

class FeatureCandidate(BaseModel):
    title: str
    description: str
    theme: str
    feedback_ids: list[str]             # evidence
    segments: list[str]
    same_as_existing: str | None        # title of an existing feature when it is a duplicate

class AnalysisReport(BaseModel):
    analyses: list[FeedbackAnalysis]
    themes: list[Theme]
    candidates: list[FeatureCandidate]
    highlights: list[str]               # 3–5 bullets for the PO
```

**Model / effort.** `claude-opus-5-5`, effort `medium`, `max_tokens` 32k, streaming helper (batches are long). Up to 40 feedbacks per call; beyond that, chunk and run a short merge call on themes and candidates.

**Prompt principles.** Separate *what the customer says* (request) from *what we would build* (candidate); merge duplicates across feedbacks; route bugs as `kind=bug` with urgency; reuse theme names from the vocabulary before inventing; judge trend against the prior counts passed in, relative to the reference date.

**Guardrails (code).** Every `feedback_id` in the output exists in the batch; every batch feedback has exactly one analysis (missing → re-ask once with the missing ids); `same_as_existing` matches an existing title or is dropped.

**Tests.** Unit: schema fixtures, guardrail checks, merge logic. Contract (live): 3 fixtures of 10 feedbacks → invariants above, "the planted duplicate is merged", "the planted bug is `kind=bug`". Eval: golden 20 feedbacks → request recall ≥ 0.8, theme precision ≥ 0.8.

---

## `prioritizer` · Arbitrer

**Mission.** Estimate RICE inputs and a MoSCoW label for each candidate, with a rationale and evidence; write a sprint recommendation with explicit trade-offs. The score itself is computed in code.

**Input.** Candidates (`id, title, description, theme, evidence: nb feedbacks, segments, quotes`), existing backlog items with their current RICE if any, locked PO overrides (`field=value`), product context (goals, capacity, constraints, RICE scales), the capacity for the next sprint.

**Output schema.**
```python
class RiceEstimate(BaseModel):
    reach: int                               # teams per quarter, per the scale in the prompt
    reach_rationale: str
    impact: Literal[0.25, 0.5, 1, 2, 3]      # massive = 3 … minimal = 0.25
    impact_rationale: str
    confidence: Literal[50, 80, 100]         # percent
    confidence_rationale: str
    effort: float                            # person-weeks
    effort_rationale: str

class Prioritization(BaseModel):
    feature_id: str
    rice: RiceEstimate
    moscow: Literal["must", "should", "could", "wont"]
    moscow_rationale: str
    risks: list[str]
    dependencies: list[str]

class PrioritizationReport(BaseModel):
    items: list[Prioritization]
    recommendation: str                      # narrative for the sprint, French
    tradeoffs: list[str]                     # the tensions the PO must own
```

**Code after the call (`domain/scoring.py`).**
- `score = reach × impact × (confidence / 100) ÷ effort`, rounded; rank by score; ties broken by evidence count.
- Locked PO overrides replace agent values before scoring; the item is tagged "ajusté par le PO".
- Capacity check: sum of `must` effort vs sprint capacity (points ↔ weeks mapping from product context) → warning on the recommendation card.
- Consistency check: `effort` in weeks vs the writer's story points later; flag drift greater than one size.

**Model / effort.** `claude-opus-5-5`, effort `high` (judgment-heavy), `max_tokens` 16k.

**Prompt principles.** Decide like a PO who must defend the sprint to the CEO and to sales: weigh breadth of evidence (many users) against depth (one strategic account) explicitly; use quarter goals as tie-breakers; say when evidence is thin (confidence 50); never move a locked override; produce trade-offs, not only a ranking.

**Guardrails (code).** Each `feature_id` exists and appears once; enums validated by the schema; locked fields unchanged (else overwritten by the lock and flagged in the run).

**Tests.** Unit: formula, ranking, ties, override precedence, capacity warning, points ↔ weeks mapping. Contract (live): the loud-minority fixture → the Enterprise item is not ranked first on reach alone and the rationale names the trade-off. Eval: rubric judge on rationales (specific, cites evidence, consistent with goals) ≥ 4 / 5 average.

---

## `writer` · Formaliser

**Mission.** Write a development-ready user story for one feature: narrative, Gherkin acceptance criteria, relative complexity, assumptions, open questions, INVEST check, and a split suggestion when too big.

**Input.** The feature (title, description, theme, evidence quotes, RICE effort if any), product context (personas, tech constraints, definition of ready, the two reference stories), optional PO instruction ("mobile seulement", "découpe en deux"), optional previous version when regenerating.

**Output schema.**
```python
class AcceptanceCriterion(BaseModel):
    given: str
    when: str
    then: str

class UserStory(BaseModel):
    title: str
    as_a: str
    i_want: str
    so_that: str
    acceptance_criteria: list[AcceptanceCriterion]       # 3–6
    complexity: Literal["XS", "S", "M", "L", "XL"]
    story_points: Literal[1, 2, 3, 5, 8, 13]
    complexity_rationale: str
    assumptions: list[str]
    open_questions: list[str]
    invest: dict[Literal["independent", "negotiable", "valuable", "estimable", "small", "testable"], bool]
    split_suggestion: list[str]                           # empty unless L / XL
```

**Model / effort.** `claude-opus-5-5`, effort `medium`, `max_tokens` 8k.

**Prompt principles.** Standard format (En tant que / Je veux / Afin de); criteria testable and independent; complexity relative to the reference stories in the product context; honest open questions rather than invented details; the PO instruction wins over defaults.

**Guardrails (code).** 3 ≤ criteria ≤ 6; `split_suggestion` non-empty iff L / XL; points consistent with the T-shirt mapping; stored as a new version, never overwritten.

**Tests.** Unit: schema, version bump, Markdown export. Contract (live): 3 features → invariants + instruction respected ("découpe en deux" → exactly two split items). Eval: rubric judge (INVEST, testability of criteria, no invented scope) ≥ 4 / 5.

---

## `assistant` · the orchestrator

**Mission.** Conversational entry point for the PO: answer questions from stored data, explain rankings, run the specialists on request, apply PO decisions.

**Tools (`@beta_tool`; thin wrappers over the same services the routes use).**

| Tool | Does |
| --- | --- |
| `list_feedbacks(status, channel, segment, since)` | read |
| `get_themes()` · `get_backlog()` · `get_feature(id)` · `get_story(feature_id)` | read, including stored rationales |
| `analyze_new_feedbacks()` | runs `analyst`; returns the report summary |
| `prioritize(capacity_points)` | runs `prioritizer` + scoring; returns ranked summary + recommendation |
| `write_story(feature_id, instruction)` | runs `writer` |
| `update_feature(id, field, value)` | PO override (locked) + re-rank in code |
| `set_product_context(markdown)` | edits the context card |

**Loop.** `client.beta.messages.tool_runner(model, tools, messages, system=[cached prompt, product context])`; each tool call and result is emitted as an SSE event so the UI shows steps; the final text streams. The conversation is stored with the full `response.content` blocks. Effort `medium`. Server-side fallbacks enabled.

**Prompt principles.** Speak as a sharp product colleague, in French, short answers, numbers always with their "why"; prefer reading stored results over re-running agents; confirm before write tools (`update_feature`, `set_product_context`); when the PO asks "pourquoi A devant B", answer from the stored rationales and name the trade-off.

**Guardrails.** Tool inputs validated by Pydantic; writes logged as runs; no tool can delete; at most 8 tool calls per turn.

**Tests.** Unit: tools with `FakeRunner` and a seeded DB; SSE event shape. Contract (live): "pourquoi A devant B ?" → cites both rationales; "prépare le sprint avec 40 points" → calls `prioritize` once and proposes a set within capacity.

---

## Evals (how we control the AI, in one page for the jury)

- `evals/golden/` — 20 feedbacks annotated by hand (expected requests, themes, kinds), 5 candidates with an expected MoSCoW band, 3 reference stories.
- `evals/run_evals.py` — runs the three specialists and computes request recall / precision, theme precision, MoSCoW agreement, and rubric scores via a judge call (Claude, rubrics in `evals/rubrics/`); prints a Markdown report with the cost. Cost cap `--max-usd 2`.
- Reports are committed under `evals/reports/<date>.md`; they become the "what we verified" section of the documentation.
