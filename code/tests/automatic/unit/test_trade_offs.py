# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Where a card for the next sprint stands against the backlog as it is now (BRD-211)."""

import pytest

from backend.domain.enumerations import PlannedSprint, TradeOffStatus
from backend.domain.trade_offs import RequestState, trade_off_status


def request(rank: int | None, sprint: PlannedSprint | None = None, open_=True) -> RequestState:
    return RequestState(open=open_, sprint=sprint, rank=rank)


NEXT = PlannedSprint.NEXT


@pytest.mark.parametrize(
    ("gains", "waits", "expected"),
    [
        (request(4), None, TradeOffStatus.TO_DECIDE),  # a suggestion, whatever its rank
        (request(4, NEXT), None, TradeOffStatus.SETTLED),  # the PO planned it
        (request(None, open_=False), None, TradeOffStatus.OUTDATED),
        (request(2), request(5, NEXT), TradeOffStatus.TO_DECIDE),  # ranked above: swap or keep
        (request(5), request(2, NEXT), TradeOffStatus.OUTDATED),  # ranked below: no swap
        (request(2), request(None, NEXT), TradeOffStatus.TO_DECIDE),  # an unranked one comes last
        (request(None), request(5, NEXT), TradeOffStatus.OUTDATED),
        (request(2, NEXT), request(5), TradeOffStatus.SETTLED),  # swapped
        (request(2), request(5, PlannedSprint.LATER), TradeOffStatus.SETTLED),  # `waits` moved
        (request(2), request(None, open_=False), TradeOffStatus.OUTDATED),
    ],
)
def test_a_card_is_to_decide_until_the_po_plans_it_or_makes_the_swap(gains, waits, expected):
    assert trade_off_status(gains, waits) is expected
