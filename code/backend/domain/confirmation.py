# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The confirmation gate (HLD-132): the assistant's commands wait for the PO's word, held by code.

A command runs only when the assistant proposed exactly that call (same tool, same
input) in its previous turn and the PO has written since: the PO's message is what
starts the turn that may run it. Any other command call is recorded and answered
"needs confirmation", so the assistant asks. At the end of a turn the recorded calls
become the next turn's confirmable set, and the rest is dropped; a « Non » therefore
leaves nothing to run. A quote inside a tool result cannot trigger a write on its
own: it would still need the PO's next message. Reads never come here.
"""

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum


class Decision(StrEnum):
    """What the gate says about one command call."""

    RUN = "run"
    ASK = "ask"


@dataclass(frozen=True)
class ProposedCall:
    """One command call: the tool and its input as normalised JSON, so equal inputs compare equal."""

    tool: str
    input: str

    @classmethod
    def of(cls, tool: str, arguments: Mapping[str, object]) -> "ProposedCall":
        """The call of `tool` with `arguments`, keys sorted."""
        return cls(tool, json.dumps(arguments, sort_keys=True, ensure_ascii=False, default=str))


class ConfirmationGate:
    """One turn's gate: `confirmable` are the calls the assistant proposed in the previous turn."""

    def __init__(self, confirmable: Iterable[ProposedCall] = ()) -> None:
        """Start the turn with what the PO may now confirm; nothing has run or been asked yet."""
        self._confirmable = frozenset(confirmable)
        self._ran: set[ProposedCall] = set()
        self._asked: list[ProposedCall] = []

    def decide(self, tool: str, arguments: Mapping[str, object]) -> Decision:
        """Run a call confirmed by the PO, once per turn; record any other and ask."""
        call = ProposedCall.of(tool, arguments)
        if call in self._confirmable and call not in self._ran:
            self._ran.add(call)
            return Decision.RUN
        if call not in self._asked:
            self._asked.append(call)
        return Decision.ASK

    def asked(self) -> list[ProposedCall]:
        """The calls this turn recorded: the next turn's confirmable set."""
        return list(self._asked)
