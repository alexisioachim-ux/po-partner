# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The cost of a call is tokens times the price per million, per category, to six decimals."""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from backend.domain.cost import ModelPrice, TokenUsage, cost_usd

PRICE = ModelPrice(
    input=Decimal("4"), output=Decimal("20"), cache_read=Decimal("0.20"), cache_write=Decimal("5")
)
MILLION = 1_000_000


@pytest.mark.parametrize(
    ("usage", "expected"),
    [
        (TokenUsage(input_tokens=MILLION), "4"),
        (TokenUsage(output_tokens=MILLION), "20"),
        (TokenUsage(cache_read_tokens=MILLION), "0.20"),
        (TokenUsage(cache_write_tokens=MILLION), "5"),
    ],
)
def test_each_category_is_priced_at_its_own_rate(usage, expected):
    assert cost_usd(usage, PRICE) == Decimal(expected)


def test_categories_add_up():
    usage = TokenUsage(
        input_tokens=1_000, output_tokens=500, cache_read_tokens=2_000, cache_write_tokens=3_000
    )
    # 0.004 input + 0.010 output + 0.0004 cache read + 0.015 cache write
    assert cost_usd(usage, PRICE) == Decimal("0.029400")


def test_no_usage_costs_nothing():
    assert cost_usd(TokenUsage(), PRICE) == Decimal("0")


def test_cost_is_rounded_half_up_to_six_decimals():
    assert cost_usd(TokenUsage(cache_read_tokens=3), PRICE) == Decimal("0.000001")  # 0.0000006
    assert cost_usd(TokenUsage(cache_read_tokens=2), PRICE) == Decimal("0.000000")  # 0.0000004


def test_usage_of_two_attempts_adds_up():
    total = TokenUsage(1, 2, 3, 4) + TokenUsage(10, 20, 30, 40)
    assert total == TokenUsage(11, 22, 33, 44)


def test_prices_read_from_json_numbers_cost_exactly():
    from_settings = ModelPrice.model_validate(
        {"input": 4.0, "output": 20.0, "cache_read": 0.2, "cache_write": 5.0}
    )
    assert cost_usd(TokenUsage(cache_read_tokens=MILLION), from_settings) == Decimal("0.200000")


def test_a_price_with_an_unknown_field_is_refused():
    with pytest.raises(ValidationError):
        ModelPrice.model_validate(
            {"input": 4, "output": 20, "cache_read": 0.2, "cache_write": 5, "batch": 2}
        )
