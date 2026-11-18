# 03 · Architecture

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

## Shape

Three containers, one compose file, one SDK. The intelligence lives in the API process as four agents; the portal is a thin client; Postgres stores facts, agent outputs and every LLM run.

```mermaid
flowchart TB
  subgraph portal["portal · React / Vite / TS · nginx"]
    UI[Inbox · Backlog · Stories · Assistant drawer]
  end
  subgraph api["api · FastAPI · Python 3.12 · uv"]
    R[routes<br/>/feedbacks /analyze /features /prioritize /stories /chat /runs]
    RT[agents/runtime.py<br/>run spec, input → typed output + RunMeta]
    AG[agents/<br/>analyst · prioritizer · writer · assistant]
    DM[domain/<br/>scoring.py · merge.py]
    DB[db/<br/>SQLModel models · session]
    IN[ingest/<br/>normalize.py · seed.py]
  end
  subgraph db["db · Postgres 16"]
    T[(feedback · theme · feature · story · run · conversation)]
  end
  N8N[n8n · optional profile<br/>email / ticket / comment → POST /feedbacks]
  CL[Claude API · claude-opus-5-5]
  UI -->|REST, SSE| R
  R --> RT --> AG
  R --> DM
  R --> DB --> T
  N8N --> R
  AG -->|anthropic SDK| CL
  R --> IN
```

### Containers

| Container | Stack | Role | Notes |
| --- | --- | --- | --- |
| `portal` | React 18, Vite, TypeScript, Tailwind, shadcn/ui, TanStack Query; nginx in prod | the PO's workspace | multi-stage Dockerfile; nginx proxies `/api` to `api` (no CORS in prod) |
| `api` | Python 3.12, uv, FastAPI, SQLModel, Pydantic v2, `anthropic` SDK | routes, domain logic, agents runtime, ingestion, evals | single uvicorn process; synchronous agent calls in the PoC |
| `db` | Postgres 16 | facts, agent outputs (JSONB), runs | volume; `create_all` at start for the PoC, Alembic later |
| `n8n` (optional, `--profile ingest`) | n8n | channel connectors → normalised `POST /feedbacks` | one exported workflow in `n8n/`; the demo uses a webhook trigger |
| `caddy` (prod only) | Caddy | TLS + reverse proxy | automatic HTTPS on the VM |

### Why these boundaries

- **Portal / API split** rather than a Python-rendered UI: a real product shape, a UI that streams, and what we would ship. The split costs one Dockerfile.
- **Agents inside the API process** rather than a worker: single-user, synchronous PoC. The runtime sits behind one function, so moving it to a worker later is cheap.
- **Domain logic outside the agents**: RICE math, ranking, capacity checks and candidate merging are pure Python, unit-tested, instant on PO edits.
- **n8n outside the intelligence**: connectors change per client; prompts and schemas do not. n8n is a plumbing option, not a dependency.

## Agents runtime (the "fast and simple" way to define agents)

One folder per agent, one small runtime, no framework.

```
api/src/po_partner/agents/
  runtime.py              # ~60 lines: load spec, call Claude, parse, record the run
  analyst/
    prompt.md             # system prompt: role, rules, scales, expectations
    schema.py             # Pydantic output model (structured outputs)
    agent.py              # AgentSpec(name, model, effort, prompt, schema, max_tokens)
  prioritizer/ ...
  writer/ ...
  assistant/
    prompt.md
    tools.py              # @beta_tool functions wrapping the specialists + DB reads/writes
    agent.py
```

```python
# runtime.py (sketch)
@dataclass(frozen=True)
class AgentSpec:
    name: str
    prompt: str                      # from prompt.md
    output: type[BaseModel] | None   # None for the chat agent
    model: str = "claude-opus-5-5"
    effort: str = "medium"           # explicit: Opus 5.5 defaults to medium
    max_tokens: int = 16000

def run(spec: AgentSpec, user_content: str, *, context: str | None = None) -> tuple[BaseModel, RunMeta]:
    system = [
        {"type": "text", "text": spec.prompt, "cache_control": {"type": "ephemeral"}},  # stable → cached
        *([{"type": "text", "text": context}] if context else []),                       # product context
    ]
    resp = client.messages.parse(
        model=spec.model, max_tokens=spec.max_tokens, system=system,
        messages=[{"role": "user", "content": user_content}],
        output_format=spec.output,
        output_config={"effort": spec.effort},
    )
    meta = RunMeta.from_usage(spec, resp.usage, elapsed)   # tokens, cache reads, cost, latency
    runs.insert(meta, output=resp.parsed_output)
    return resp.parsed_output, meta
```

- **Specialists** (`analyst`, `prioritizer`, `writer`) are single structured calls: `client.messages.parse(output_format=PydanticModel)`. One call, one typed object. Long inputs go through the streaming helper (`client.messages.stream` + `get_final_message()`) to stay clear of HTTP timeouts.
- **Assistant** is a tool-using chat: `@beta_tool` functions + `client.beta.messages.tool_runner(...)`. Its tools *are* the specialists, plus reads/writes on the DB. Answers stream to the portal over SSE.
- **Thinking.** Adaptive by default on Opus 5.5; we set `output_config.effort` per agent (analyst `medium`, prioritizer `high`, writer `medium`, assistant `medium`). Thinking stays hidden; rationales are explicit schema fields, which is what the PO needs.
- **Testability.** `run()` sits behind a `Runner` protocol; tests inject a `FakeRunner` returning fixtures. Routes never call agents directly.

## The four agents, component view

Lower-level view of the runtime section above: who triggers each agent, what each agent receives and returns, and what happens to the output before it reaches the database. Agents are stateless; the database is their shared memory.

```mermaid
flowchart LR
  subgraph triggers["Triggers · one service function per action, shared by buttons and chat"]
    direction TB
    B1["Bouton Analyser<br/>POST /analyze"]
    B2["Bouton Prioriser<br/>POST /prioritize"]
    B3["Bouton Rédiger la story<br/>POST /features/:id/story"]
    B4["Assistant drawer<br/>POST /chat · SSE"]
  end

  subgraph assistant["assistant · orchestrator · tool runner loop · effort medium"]
    direction TB
    AP["prompt.md + product context<br/>cached system blocks"]
    AT["@beta_tool tools<br/>analyze_new_feedbacks · prioritize · write_story<br/>list_feedbacks · get_themes · get_backlog · get_story<br/>update_feature · set_product_context"]
    AP --- AT
  end

  subgraph specialists["specialists · one structured call each · messages.parse"]
    direction TB
    A1["analyst · effort medium<br/>in: ≤ 40 feedbacks + theme vocabulary + existing titles<br/>out: AnalysisReport"]
    A2["prioritizer · effort high<br/>in: candidates + evidence + product context + locked overrides<br/>out: PrioritizationReport"]
    A3["writer · effort medium<br/>in: feature + evidence + reference stories + instruction<br/>out: UserStory"]
  end

  RT["agents/runtime.py<br/>run(spec, input) → typed output + RunMeta<br/>prompt cache · usage → cost · latency"]

  subgraph domain["domain · pure Python · unit-tested"]
    direction TB
    MG["merge.py<br/>candidates ↔ existing features<br/>same_as_existing + title similarity"]
    SC["scoring.py<br/>RICE score · rank · capacity check<br/>locked overrides win"]
  end

  DB[("Postgres<br/>feedback · theme · feature<br/>story · run · conversation")]
  CL["Claude API<br/>claude-opus-5-5"]

  B1 --> A1
  B2 --> A2
  B3 --> A3
  B4 --> AT
  AT -->|"as tools"| A1
  AT -->|"as tools"| A2
  AT -->|"as tools"| A3
  AT -->|"reads"| DB
  AT -->|"override → instant re-rank"| SC
  A1 & A2 & A3 --> RT
  RT <-->|"anthropic SDK"| CL
  assistant <-->|"tool_runner · streaming"| CL
  RT -->|"run row"| DB
  A1 -->|"AnalysisReport"| MG --> DB
  A2 -->|"PrioritizationReport"| SC --> DB
  A3 -->|"UserStory · new version"| DB
```

How to read it:

- **Same path for buttons and chat.** A button calls a service function; the assistant calls the same function as a tool. The assistant adds conversation and composition, nothing else.
- **Specialists never call each other.** The hand-off between them goes through the database: the analyst writes feature candidates, the prioritizer reads candidates and writes scores, the writer reads one feature and writes a story. Composition belongs to the assistant and to the PO.
- **One runtime for every call.** Cached system prompt, structured output, usage turned into a `run` row (tokens, cache reads, cost, latency). The assistant's loop uses the tool runner but records its calls the same way.
- **Domain code sits between the agent and the database.** The analyst's candidates go through `merge.py` (dedup against existing features); the prioritizer's estimates go through `scoring.py` (score, rank, capacity). The writer's story is stored as a new version.
- **PO overrides bypass the LLM.** An edit locks the field, re-ranks in code instantly, and is passed as a constraint on the next prioritizer run.
- **Streaming to the portal.** `POST /chat` emits `tool_call`, `tool_result`, `text_delta` and `done` events, so the drawer shows each step ("Analyse de 5 feedbacks…") before the answer.

## Orchestration flows

| Flow | Trigger | Steps | Mode |
| --- | --- | --- | --- |
| Ingest | n8n webhook / seed / "Simuler" | normalise (channel, author, segment, date, text) → insert `feedback(status=nouveau)` | sync |
| Analyse | **Analyser**, assistant tool | load `nouveau` feedbacks + theme vocabulary + existing feature titles → `analyst` (one call ≤ 40 feedbacks, chunk + merge beyond) → upsert analyses, themes, candidates (`merge.py` dedups against existing features by title similarity + the agent's `same_as_existing` hints) | sync, ~15–60 s |
| Prioritise | **Prioriser**, assistant tool | load candidates + evidence + product context + locked PO overrides → `prioritizer` → store RICE inputs & MoSCoW → `scoring.py` computes score, rank, capacity check | sync, ~20–40 s |
| Re-rank on edit | PO edits a RICE input | `scoring.py` only, no LLM | instant |
| Write story | **Rédiger la story**, assistant tool | feature + evidence + instruction → `writer` → store story (new version) | sync, ~10–20 s |
| Chat | assistant drawer | tool runner loop; each tool call emitted as an SSE event; final text streamed | SSE |

Synchronous calls are right for a single-user PoC and keep the code honest. The roadmap moves Analyse / Prioritise to a job table + worker, same functions.

## Data model (Postgres; JSONB where the shape belongs to the agent)

| Table | Key columns |
| --- | --- |
| `feedback` | id, channel (email / ticket / comment), source_ref, author, company, segment, received_at, raw_text, status (nouveau / analysé), analysis JSONB (summary, sentiment, urgency, themes[], requests[]), analyzed_run_id |
| `theme` | id, name, description, trend, trend_rationale, feedback_ids[], updated_at |
| `feature` | id, title, description, theme_id, origin (feedback / backlog), feedback_ids[], segments[], rice JSONB (reach, impact, confidence, effort, rationale per field, locked_fields[]), score, rank, moscow, moscow_rationale, risks[], dependencies[], status (candidat / retenu / écarté), prioritized_run_id |
| `story` | id, feature_id, version, title, as_a, i_want, so_that, acceptance_criteria JSONB, complexity JSONB (tshirt, points, rationale), assumptions[], open_questions[], invest JSONB, split_suggestion[], instruction, run_id |
| `run` | id, agent, model, effort, input_ref, input_tokens, output_tokens, cache_read_tokens, cost_usd, duration_ms, status, error, output JSONB, created_at |
| `conversation` | id, messages JSONB (full `response.content` appended, never text only), created_at |
| `product_context` | id, markdown, updated_at |

## API (FastAPI, `/api/v1`)

| Method & path | Purpose |
| --- | --- |
| `POST /feedbacks` (bulk) · `GET /feedbacks?status&channel&segment` | ingest / list |
| `POST /analyze` | run analyst on `nouveau` feedbacks; returns themes, candidates, highlights, run meta |
| `GET /themes` | themes with counts and trend |
| `GET /features` · `PATCH /features/{id}` | backlog; PO overrides (lock + re-rank in code) |
| `POST /prioritize` | run prioritizer; returns ranked items + recommendation + capacity check |
| `POST /features/{id}/story` · `GET /stories/{id}` · `PATCH /stories/{id}` | write / read / edit |
| `POST /chat` (SSE) | assistant; events: `tool_call`, `tool_result`, `text_delta`, `done` |
| `GET /runs` | telemetry for the UI and the documentation |
| `GET /health` · `POST /seed` | ops |

OpenAPI is generated by FastAPI; the portal uses hand-written typed fetchers (cheaper than a generated client at this size).

## Cross-cutting

**Configuration.** `.env` → `ANTHROPIC_API_KEY`, `DATABASE_URL`, `MODEL`, per-agent `EFFORT_*`, `APP_LANG=fr`. Same image dev and prod.

**Observability.** Every LLM call → one `run` row (tokens, cache reads, cost from a price table, latency, output). Structured JSON logs. `GET /runs` feeds a small **Coût & latence** panel in the UI: the jury sees what a Monday morning costs. OpenTelemetry is a one-flag addition on the roadmap (the SDK emits spans natively).

**Cost control.** Prompt caching on system prompts and product context; a test asserts `usage.cache_read_input_tokens > 0` on the second call. Rough budget on Opus 5.5 ($4 / $20 per MTok):

| Operation | Approx. tokens | Approx. cost |
| --- | --- | --- |
| Analyse 60 feedbacks | 10k in / 6k out | $0.16 |
| Prioritise 20 candidates | 8k in / 4k out | $0.11 |
| One story | 3k in / 1.5k out | $0.04 |
| One chat turn with a tool call | 5k in / 0.5k out | $0.03 |
| Full demo | | under $1 |

**Reliability.** SDK retries on 429 / 5xx are on by default; explicit timeouts; errors stored on the `run` row and surfaced in the UI with a retry button; `stop_reason` always checked before reading content. Server-side fallbacks (`fallbacks="default"`) on the chat agent so a safety refusal degrades gracefully.

**Security and privacy (PoC level).** API key only in the API container; the portal never talks to Anthropic; no auth (single PO, unlisted URL); Postgres not exposed; non-root containers; pinned dependencies; synthetic data only. Roadmap: SSO, PII gate before the LLM, retention policy. Note for the jury: `inference_geo` pins inference to a geography (today `global` or `us`); there is no EU pin, which is exactly why an EU-hosted PII-scrubbing step (cherry option A) matters for French enterprise clients.

**Testing.** Three levels, detailed in `04-agents.md` and `05-build-plan.md`: unit (scoring, merge, schemas, routes with `FakeRunner`; in CI), contract (each agent on 3 fixtures, live, invariants; manual), evals (golden set + rubric judge; manual with a cost cap; reports committed).

## Claude platform features used, and why

| Feature | Where | Why |
| --- | --- | --- |
| `claude-opus-5-5`, adaptive thinking, `output_config.effort` | all agents | one capable model; effort is the one knob per agent |
| Structured outputs (`messages.parse`, Pydantic) | specialists | typed, validated outputs; no prose parsing; schemas double as UI contracts |
| Tool runner (`@beta_tool`, `beta.messages.tool_runner`) | assistant | agents-as-tools without a hand-written loop |
| Streaming (`messages.stream`) → SSE | assistant, long specialist calls | responsive UI, no HTTP timeouts |
| Prompt caching (`cache_control`) | system prompts, product context | cost and latency; measurable |
| Server-side fallbacks | assistant | graceful degradation on refusals |
| Mid-conversation system messages | assistant | inject PO overrides and operator rules without breaking the cache |
| Message Batches API | roadmap (nightly ingestion) | 50 % cost on bulk |
| OpenTelemetry spans | roadmap | traces in the client's observability stack |
| Managed Agents scheduled deployments | roadmap | weekly digest without our own scheduler |

## PoC → production

| Concern | PoC | Production |
| --- | --- | --- |
| Ingestion | seed + one n8n webhook | n8n or native connectors (Gmail, Zendesk, Intercom, Jira), idempotent `source_ref`, job queue, nightly Batches |
| Concurrency | single user, sync | job table + worker (same functions), SSE / WebSocket progress |
| Similarity / dedup | in-context + title similarity | embeddings + pgvector, cross-batch theme memory |
| Memory of decisions | locked fields on `feature` | decision history, "why we said no" log, roadmap snapshots |
| Users | one PO | SSO / OIDC, workspaces, roles (PO, stakeholder read-only) |
| Evals | pytest, on demand | eval suite in CI with a budget, prompt hill-climbing, regression gates |
| Privacy | synthetic data, EU VM | PII gate (EU-hosted model or Presidio), retention, DPA, audit log |
| Observability | `run` table + logs | OpenTelemetry → Grafana / Langfuse, cost per workspace, alerts |
| Deploy | one VM, compose, Caddy | container platform (Scaleway Containers / k8s), managed Postgres, secrets manager, blue-green |
| Integrations | copy as Markdown | push stories to Jira / Linear with approval, Slack digest |

## Deployment

- **Dev.** `docker compose up` (portal on :5173 with HMR, api on :8000, db on :5432). `make seed` loads the dataset.
- **Prod.** One VM (Scaleway DEV1-M or equivalent, EU). `compose.prod.yml` adds Caddy with automatic TLS on a subdomain; images built on the VM (`make deploy` = rsync + `docker compose up -d --build`). Nightly `pg_dump` to a volume.
- **CI (GitHub Actions).** ruff + pytest unit on every push; image build on main. Live contract tests and evals are manual (`make evals`) with a cost cap.
