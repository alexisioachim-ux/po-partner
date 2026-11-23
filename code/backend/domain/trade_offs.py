# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Where a card for the next sprint stands against the backlog as it is now (BRD-211).

A card is a suggestion or an arbitrage. A suggestion names one open customer
request, planned into no sprint, worth planning into the next sprint. An
arbitrage questions the PO's plan: it offers to take `waits`, planned into the
next sprint, out of it and plan `gains`, planned into no sprint, instead. The
MoSCoW labels are for the quarter and a card never changes them.

So a stored card is outdated once one of its requests is closed, settled once
`gains` is planned or `waits` has left the next sprint, and still to decide
otherwise. The backlog checks each stored card this way whenever it is shown,
the simulation included.
"""

from dataclasses import dataclass

from backend.domain.enumerations import PlannedSprint, TradeOffStatus


@dataclass(frozen=True)
class RequestState:
    """What the check needs of one request of a card, as it is now."""

    open: bool
    sprint: PlannedSprint | None


def trade_off_status(gains: RequestState, waits: RequestState | None) -> TradeOffStatus:
    """Outdated once a request closed; settled once the PO planned `gains` or moved `waits`."""
    if not gains.open or (waits is not None and not waits.open):
        return TradeOffStatus.OUTDATED
    if gains.sprint is not None or (waits is not None and waits.sprint != PlannedSprint.NEXT):
        return TradeOffStatus.SETTLED
    return TradeOffStatus.TO_DECIDE
