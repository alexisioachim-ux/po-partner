# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""How an error is told where it is stored or shown: a run's errors, a call's row, a tool's answer.

Its class and message, cut to one length. A validation error is told by where it
failed, never by the values it holds: they can be a customer's words, which stay at
the source (HLD-050).
"""

from pydantic import ValidationError

ERROR_MAX_CHARS = 300  # an error description, not a document


def describe_error(error: BaseException) -> str:
    """The error's class and message, short; a validation error by where it failed only."""
    if isinstance(error, ValidationError):
        return describe_validation_error(error, error.title)
    return f"{type(error).__name__}: {error}"[:ERROR_MAX_CHARS]


def describe_validation_error(error: ValidationError, subject: str) -> str:
    """Where `subject` (an answer, a tool's input, an item) broke its schema, never its content."""
    first = error.errors(include_input=False, include_url=False)[0]
    location = ".".join(str(part) for part in first["loc"]) or subject
    text = f"invalid {subject}: {error.error_count()} error(s), first {first['type']} at {location}"
    return text[:ERROR_MAX_CHARS]
