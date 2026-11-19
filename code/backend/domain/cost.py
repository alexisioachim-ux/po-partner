# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""What a Claude call costs: its tokens times the price table, computed in code.

Prices are USD per million tokens, per model, read from the `model_prices`
setting (Anthropic's published list). Input, output, cache reads and cache writes
are priced apart. Cache writes use the 5-minute rate, the only cache lifetime the
runtime asks for. Thinking is billed as output and already counted there by the API.
"""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from pydantic import BaseModel, ConfigDict

TOKENS_PER_PRICE_UNIT = 1_000_000  # prices are per million tokens
COST_PRECISION = Decimal("0.000001")  # six decimals, the scale of `ai_call.cost_usd`


class ModelPrice(BaseModel):
    """USD per million tokens for one model."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    input: Decimal
    output: Decimal
    cache_read: Decimal
    cache_write: Decimal


@dataclass(frozen=True)
class TokenUsage:
    """Tokens of one attempt as the API reports them; `input_tokens` excludes cached tokens."""

    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0

    def __add__(self, other: "TokenUsage") -> "TokenUsage":
        """Tokens of two attempts together."""
        return TokenUsage(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
            cache_read_tokens=self.cache_read_tokens + other.cache_read_tokens,
            cache_write_tokens=self.cache_write_tokens + other.cache_write_tokens,
        )


def cost_usd(usage: TokenUsage, price: ModelPrice) -> Decimal:
    """What `usage` costs at `price`, in USD, rounded half up to six decimals."""
    total = (
        usage.input_tokens * price.input
        + usage.output_tokens * price.output
        + usage.cache_read_tokens * price.cache_read
        + usage.cache_write_tokens * price.cache_write
    ) / TOKENS_PER_PRICE_UNIT
    return total.quantize(COST_PRECISION, rounding=ROUND_HALF_UP)
