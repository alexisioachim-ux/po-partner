# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The pseudonymous customer key (HLD-119): who wrote a feedback, without knowing who it is.

The key is an HMAC-SHA256 keyed by `PSEUDONYM_SECRET`, so it cannot be recomputed
from a name or an email without the secret. It is built from the email, else the
author name, else the item's own reference: an anonymous submission counts as one
separate customer. Each case carries a label, so a name written like an email
never shares a key with that email.
"""

import hashlib
import hmac
import unicodedata

from backend.domain.enumerations import Source


def customer_key(
    secret: str, *, source: Source, source_ref: str, email: str | None, author: str | None
) -> str:
    """Return the customer key as 64 hexadecimal characters; neither input can be read back."""
    identity = _labelled_identity(source, source_ref, email, author)
    return hmac.new(secret.encode(), identity.encode(), hashlib.sha256).hexdigest()


def _labelled_identity(
    source: Source, source_ref: str, email: str | None, author: str | None
) -> str:
    """The value to hash: the first identity present, with the label of its kind."""
    if normalised_email := _normalised(email):
        return f"email:{normalised_email}"
    if normalised_author := _normalised(author):
        return f"author:{normalised_author}"
    return f"anonymous:{source.value}:{source_ref}"


def _normalised(value: str | None) -> str:
    """Trim and case-fold, so one person typing differently stays one customer; may be empty."""
    return unicodedata.normalize("NFKC", value or "").strip().casefold()
