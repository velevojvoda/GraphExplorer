"""Tests for parsing filter queries."""

import pytest

from graph_platform import FilterCondition, FilterError, parse_filter


def test_parses_attribute_comparator_and_value():
    assert parse_filter("Age >= 30") == FilterCondition("Age", ">=", "30")


@pytest.mark.parametrize("comparator", ["==", "!=", ">=", "<=", ">", "<"])
def test_every_comparator_is_supported(comparator):
    assert parse_filter(f"Age {comparator} 30") == FilterCondition("Age", comparator, "30")


def test_spaces_around_comparator_are_optional():
    assert parse_filter("Age>=30") == FilterCondition("Age", ">=", "30")


def test_surrounding_spaces_are_removed():
    assert parse_filter("   Age   <   30   ") == FilterCondition("Age", "<", "30")


def test_value_can_contain_spaces():
    assert parse_filter("Name == John Doe") == FilterCondition("Name", "==", "John Doe")


def test_value_can_contain_comparator_characters():
    assert parse_filter("Note == a>b") == FilterCondition("Note", "==", "a>b")


def test_value_stays_text():
    assert isinstance(parse_filter("Age > 30").value, str)


@pytest.mark.parametrize(
    "query", ["", "   ", "Age", "Age = 30", "Age => 30", ">= 30", "Age >="]
)
def test_invalid_query_raises_filter_error(query):
    with pytest.raises(FilterError):
        parse_filter(query)


def test_filter_error_is_value_error():
    assert issubclass(FilterError, ValueError)