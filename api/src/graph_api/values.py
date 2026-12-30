"""Conversion of text to the types allowed for attributes."""

from __future__ import annotations
import re
from datetime import date

from graph_api.model import AttributeValue

# Numbers with leading zeros or a plus sign (e.g. phone numbers) stay text.
_INT = re.compile(r"-?(0|[1-9][0-9]*)")
_FLOAT = re.compile(r"-?(0|[1-9][0-9]*)\.[0-9]+")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def convert_value(text: str) -> AttributeValue:
    """Return text as int, float or date if it is written as one, otherwise as str.

    Example: "25" is 25, "1.75" is 1.75, "2026-01-15" is a date, "Alice" stays text.
    """
    text = text.strip()
    if _INT.fullmatch(text):
        return int(text)
    if _FLOAT.fullmatch(text):
        return float(text)
    if _DATE.fullmatch(text):
        try:
            return date.fromisoformat(text)
        except ValueError:  # looks like a date but does not exist, e.g. 2026-02-31
            return text
    return text
