# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Where a card for the next sprint stands against the backlog as it is now (BRD-211).

A card is a suggestion or an arbitrage. A suggestion names one open customer
request, planned into no sprint, worth planning into the next sprint. An
arbitrage questions the PO's plan: it offers to take `waits`, planned into the
next sprint, out of it and plan `gains`, planned into no sprint and ranked above
it, instead. The MoSCoW labels are for the quarter and a card never changes them.

So a stored card is settled once `gains` is planned or `waits` has left the next
sprint; outdated once one of its requests is closed or, for an arbitrage, once
`gains` no longer ranks above `waits`; and still to decide otherwise. The
backlog checks each stored card this way whenever it is shown, the simulation
included.
"""

from dataclasses import dataclass

from backend.domain.enumerations import PlannedSprint, TradeOffStatus


@dataclass(frozen=True)
class RequestState:
    """What the check needs of one request of a card, as it is now."""

    open: bool
    sprint: PlannedSprint | None
    rank: int | None


def trade_off_status(gains: RequestState, waits: RequestState | None) -> TradeOffStatus:
    """Where a card stands; the module docstring gives the rules."""
    if not gains.open or (waits is not None and not waits.open):
        return TradeOffStatus.OUTDATED
    if gains.sprint is not None or (waits is not None and waits.sprint != PlannedSprint.NEXT):
        return TradeOffStatus.SETTLED
    if waits is not None and not _ranks_above(gains, waits):
        return TradeOffStatus.OUTDATED
    return TradeOffStatus.TO_DECIDE


def _ranks_above(gains: RequestState, waits: RequestState) -> bool:
    """Whether `gains` comes before `waits` in the ranking; unranked comes last."""
    if gains.rank is None:
        return False
    return waits.rank is None or gains.rank < waits.rank
