# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The two ways texts are compared in code, so the same words written differently still match.

`comparable` sets aside case, spacing and the apostrophe style: a quote is
verbatim when its comparable form is inside the feedback's (guardrails).
`normalise_title` also sets accents aside: two theme names or feature titles are
the same when their normalised forms are equal (merge).
"""

import unicodedata

APOSTROPHES = str.maketrans({"’": "'", "‘": "'", "ʼ": "'"})


def comparable(value: str) -> str:
    """Unicode NFKC, apostrophes unified, spaces collapsed, case folded."""
    unified = unicodedata.normalize("NFKC", value).translate(APOSTROPHES)
    return " ".join(unified.split()).casefold()


def normalise_title(value: str) -> str:
    """The comparable form without accents."""
    decomposed = unicodedata.normalize("NFKD", value)
    return comparable("".join(char for char in decomposed if not unicodedata.combining(char)))
