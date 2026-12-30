"""Tests for converting text to attribute types."""

from datetime import date

import pytest

from graph_api import convert_value


@pytest.mark.parametrize(
    "text, expected",
    [
        ("25", 25),
        (" -3 ", -3),
        ("1.75", 1.75),
        ("2026-01-15", date(2026, 1, 15)),
        ("2026-02-31", "2026-02-31"),
        ("021", "021"),
        ("+38121", "+38121"),
        ("true", "true"),
        ("nan", "nan"),
        ("Novi Sad", "Novi Sad"),
        ("", ""),
    ],
)
def test_values_get_their_type(text, expected):
    value = convert_value(text)
    assert value == expected
    assert type(value) is type(expected)
