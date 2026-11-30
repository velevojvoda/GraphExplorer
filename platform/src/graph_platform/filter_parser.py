"""Parsing of filter queries of the form ``<attribute> <comparator> <value>``.

Example: ``"Age >= 30"`` is parsed into attribute ``"Age"``, comparator ``">="``
and value ``"30"``. The value stays text; the filter converts it to the type
of the attribute it is compared with.
"""

from __future__ import annotations
from dataclasses import dataclass

# Two-character comparators come first, so that ">=" is not read as ">".
COMPARATORS = ("==", "!=", ">=", "<=", ">", "<")


class FilterError(ValueError):
    """Raised when a filter query is not valid."""


@dataclass(frozen=True)
class FilterCondition:
    """One parsed filter query, e.g. ``FilterCondition("Age", ">=", "30")``."""

    attribute: str
    comparator: str
    value: str


def parse_filter(query: str) -> FilterCondition:
    """Split a filter query into attribute, comparator and value.

    Spaces around the comparator are optional: ``"Age>=30"`` and
    ``"Age >= 30"`` give the same result. The value may contain spaces.

    :param query: The query, e.g. ``"Age >= 30"``.
    :return: The parsed condition. Its value is still text.

    Raises FilterError if the query has no supported comparator,
    or if the attribute or the value is missing.
    """
    text = query.strip()
    position, comparator = _find_comparator(text)
    attribute = text[:position].strip()
    value = text[position + len(comparator):].strip()

    if not attribute or any(char in attribute for char in "=!<>"):
        raise FilterError(
            f"Invalid filter '{query}'; use <attribute> <comparator> <value>, "
            f"where comparator is one of {', '.join(COMPARATORS)}"
        )
    if not value:
        raise FilterError(f"Invalid filter '{query}'; the value is missing")
    return FilterCondition(attribute, comparator, value)


def _find_comparator(text: str) -> tuple[int, str]:
    """Return the position and the comparator that appears first in text.

    Raises FilterError if text contains no supported comparator.
    """
    for position in range(len(text)):
        for comparator in COMPARATORS:
            if text.startswith(comparator, position):
                return position, comparator
    raise FilterError(
        f"Invalid filter '{text}'; the comparator must be one of {', '.join(COMPARATORS)}"
    )