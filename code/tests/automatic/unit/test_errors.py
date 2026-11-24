# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""How an error is told (M25): class and message, short; a validation error never shows its values."""

import pytest
from pydantic import BaseModel, ValidationError

from backend.errors import ERROR_MAX_CHARS, describe_error, describe_validation_error


class Item(BaseModel):
    author: int


def validation_error() -> ValidationError:
    with pytest.raises(ValidationError) as caught:
        Item.model_validate({"author": "Camille Dupont"})
    return caught.value


def test_an_error_is_told_by_its_class_and_message_cut_short():
    assert describe_error(TimeoutError("read timed out")) == "TimeoutError: read timed out"
    assert len(describe_error(ValueError("x" * 1000))) == ERROR_MAX_CHARS


def test_a_validation_error_says_where_it_failed_never_what_it_held():
    told = describe_error(validation_error())
    assert told == "invalid Item: 1 error(s), first int_parsing at author"
    assert "Camille" not in told
    assert describe_validation_error(validation_error(), "input").startswith("invalid input: ")
