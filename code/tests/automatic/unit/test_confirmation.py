# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The confirmation gate (HLD-132): a command runs only on the PO's word, given in their next message."""

from backend.domain.confirmation import ConfirmationGate, Decision, ProposedCall

DISCARD = {"edits": [{"feature_id": "f-1", "status": "discarded"}]}


def next_turn(gate: ConfirmationGate) -> ConfirmationGate:
    """The gate of the following turn: what this one asked becomes confirmable."""
    return ConfirmationGate(gate.asked())


def test_a_call_never_proposed_asks_and_is_kept_as_a_proposal():
    gate = ConfirmationGate()
    assert gate.decide("save_edits", DISCARD) is Decision.ASK
    assert gate.asked() == [ProposedCall.of("save_edits", DISCARD)]


def test_the_same_call_in_the_next_turn_runs():
    first = ConfirmationGate()
    first.decide("save_edits", DISCARD)
    assert next_turn(first).decide("save_edits", DISCARD) is Decision.RUN


def test_the_same_call_twice_in_the_proposing_turn_still_asks():
    gate = ConfirmationGate()
    assert [gate.decide("save_edits", DISCARD) for _ in range(2)] == [Decision.ASK, Decision.ASK]
    assert len(gate.asked()) == 1


def test_a_confirmed_call_runs_once_per_turn():
    first = ConfirmationGate()
    first.decide("save_edits", DISCARD)
    second = next_turn(first)
    assert [second.decide("save_edits", DISCARD) for _ in range(2)] == [Decision.RUN, Decision.ASK]


def test_a_changed_input_or_another_tool_asks_again():
    first = ConfirmationGate()
    first.decide("save_edits", DISCARD)
    second = next_turn(first)
    keep = {"edits": [{"feature_id": "f-1", "status": "selected"}]}
    assert second.decide("save_edits", keep) is Decision.ASK
    assert second.decide("prioritise_now", {}) is Decision.ASK


def test_a_proposal_not_repeated_is_dropped_after_one_turn():
    first = ConfirmationGate()
    first.decide("save_edits", DISCARD)
    second = next_turn(first)  # the PO said « Non »: the assistant calls nothing
    third = next_turn(second)
    assert third.decide("save_edits", DISCARD) is Decision.ASK


def test_key_order_does_not_change_the_call():
    reordered = {"edits": [{"status": "discarded", "feature_id": "f-1"}]}
    assert ProposedCall.of("save_edits", DISCARD) == ProposedCall.of("save_edits", reordered)
