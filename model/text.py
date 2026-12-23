"""Text normalisation shared by the feature builder and title search."""

from __future__ import annotations

import re
import unicodedata


def normalize(text: str) -> str:
    """Lowercase, strip accents, and turn punctuation into single spaces."""
    decomposed = unicodedata.normalize("NFKD", str(text or ""))
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", " ", plain.lower()).strip()


def compact(text: str) -> str:
    """Normalised text without spaces, so "J.J. Abrams" becomes one token."""
    return normalize(text).replace(" ", "")
