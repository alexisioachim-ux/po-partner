# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""One reviewer call: the agents' latest outputs in, one typed verdict per output out.

Each output is sent as its `ai_call` row keeps it, under a ref of its own and the
name of the agent that wrote it. The rulebooks follow the prompt, the product
context first: each agent is judged against its own. Everything goes as JSON, so a
quote inside an output cannot break the structure.
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import anthropic

from backend.agents.reviewer.schema import ReviewReport
from backend.agents.runtime import AgentResult, AgentSettings, call_agent

REVIEWER_RULEBOOKS = ("product-context", "analysis-rules", "judgement-rules", "story-standards")
PROMPT = (Path(__file__).parent / "prompt.md").read_text(encoding="utf-8")


@dataclass(frozen=True)
class ReviewedOutput:
    """One output to judge: its ref, the agent that wrote it, when, and what its row keeps."""

    ref: str
    agent: str
    written_at: datetime
    output: dict[str, Any]


def review_outputs(
    client: anthropic.Anthropic,
    settings: AgentSettings,
    rulebooks: Mapping[str, str],
    outputs: Sequence[ReviewedOutput],
) -> AgentResult[ReviewReport]:
    """Judge `outputs`; `rulebooks` holds the texts named in `REVIEWER_RULEBOOKS`."""
    system_blocks = [PROMPT, *(rulebooks[name] for name in REVIEWER_RULEBOOKS)]
    content = {
        "outputs": [
            {
                "ref": item.ref,
                "agent": item.agent,
                "written_at": item.written_at.isoformat(),
                "output": item.output,
            }
            for item in outputs
        ]
    }
    user_content = json.dumps(content, ensure_ascii=False, default=str)
    return call_agent(client, settings, system_blocks, user_content, ReviewReport)
