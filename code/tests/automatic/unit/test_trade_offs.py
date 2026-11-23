# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Where a card for the next sprint stands against the backlog as it is now (BRD-211)."""

import pytest

from backend.domain.enumerations import PlannedSprint, TradeOffStatus
from backend.domain.trade_offs import RequestState, trade_off_status

UNPLANNED = RequestState(open=True, sprint=None)
IN_NEXT = RequestState(open=True, sprint=PlannedSprint.NEXT)
LATER = RequestState(open=True, sprint=PlannedSprint.LATER)
CLOSED = RequestState(open=False, sprint=None)


@pytest.mark.parametrize(
    ("gains", "waits", "expected"),
    [
        (UNPLANNED, None, TradeOffStatus.TO_DECIDE),  # a suggestion
        (IN_NEXT, None, TradeOffStatus.SETTLED),  # the PO planned it
        (CLOSED, None, TradeOffStatus.OUTDATED),
        (UNPLANNED, IN_NEXT, TradeOffStatus.TO_DECIDE),  # an arbitrage: swap or keep
        (IN_NEXT, UNPLANNED, TradeOffStatus.SETTLED),  # swapped
        (UNPLANNED, LATER, TradeOffStatus.SETTLED),  # `waits` moved out of the next sprint
        (UNPLANNED, CLOSED, TradeOffStatus.OUTDATED),
    ],
)
def test_a_card_is_to_decide_until_the_po_plans_it_or_makes_the_swap(gains, waits, expected):
    assert trade_off_status(gains, waits) is expected
