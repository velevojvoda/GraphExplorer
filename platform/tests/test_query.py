from datetime import date

import pytest

from graph_api import Edge, Graph, Node
from graph_platform import FilterError, filter_graph, search


@pytest.fixture
def graph():
    g = Graph()
    g.add_node(Node("1", {"Name": "Anja", "Age": 25, "Height": 160.5, "Born": date(2000, 5, 1)}))
    g.add_node(Node("2", {"Name": "Nina", "Age": 30, "Height": 175.0}))
    g.add_node(Node("3", {"Name": "Filip", "Age": 15}))
    g.add_node(Node("4", {"Name": "Tanja", "City": "Novi Sad"}))
    g.add_edge(Edge("e1", "1", "2"))
    g.add_edge(Edge("e2", "2", "3"))
    g.add_edge(Edge("e3", "3", "1"))
    g.add_edge(Edge("e4", "1", "4"))
    return g


def ids(items):
    return [x.id for x in items]


def test_search_matches_attribute_value(graph):
    assert ids(search(graph, "Nina").nodes) == ["2"]


def test_search_matches_part_of_value(graph):
    assert ids(search(graph, "anj").nodes) == ["1", "4"]


def test_search_matches_attribute_name(graph):
    assert ids(search(graph, "born").nodes) == ["1"]


def test_search_ignores_case(graph):
    assert ids(search(graph, "ANJA").nodes) == ids(search(graph, "anja").nodes)


def test_search_matches_numbers_and_dates(graph):
    assert ids(search(graph, "25").nodes) == ["1"]
    assert ids(search(graph, "160.5").nodes) == ["1"]
    assert ids(search(graph, "2000-05").nodes) == ["1"]


def test_search_without_match_returns_empty_graph(graph):
    result = search(graph, "xyz")
    assert result.nodes == [] and result.edges == []


@pytest.mark.parametrize("query", ["", "   "])
def test_empty_search_keeps_whole_graph(graph, query):
    result = search(graph, query)
    assert ids(result.nodes) == ids(graph.nodes)
    assert ids(result.edges) == ids(graph.edges)


def test_search_keeps_only_edges_between_matching_nodes(graph):
    assert ids(search(graph, "anj").edges) == ["e4"]


def test_search_does_not_change_original_graph(graph):
    search(graph, "Filip")
    assert len(graph.nodes) == 4 and len(graph.edges) == 4


def test_search_can_be_chained(graph):
    result = search(search(graph, "anj"), "novi")
    assert ids(result.nodes) == ["4"]


@pytest.mark.parametrize(
    "query, expected",
    [
        ("Age == 25", ["1"]),
        ("Age != 25", ["2", "3"]),
        ("Age > 25", ["2"]),
        ("Age >= 25", ["1", "2"]),
        ("Age < 25", ["3"]),
        ("Age <= 25", ["1", "3"]),
    ],
)
def test_filter_supports_every_comparator(graph, query, expected):
    assert ids(filter_graph(graph, query).nodes) == expected


def test_filter_compares_int_as_number_not_text(graph):
    # As text "15" < "9", but as a number 15 > 9.
    assert ids(filter_graph(graph, "Age > 9").nodes) == ["1", "2", "3"]


def test_filter_compares_float(graph):
    assert ids(filter_graph(graph, "Height > 170.5").nodes) == ["2"]
    assert ids(filter_graph(graph, "Height <= 160.5").nodes) == ["1"]


def test_filter_accepts_whole_number_for_float_attribute(graph):
    assert ids(filter_graph(graph, "Height < 170").nodes) == ["1"]


def test_filter_compares_int_and_float_of_same_attribute(graph):
    graph.update_node("3", {"Height": 180})
    assert ids(filter_graph(graph, "Height > 170.5").nodes) == ["2", "3"]
    assert ids(filter_graph(graph, "Height == 180").nodes) == ["3"]


def test_filter_wrong_type_for_int_and_float_raises(graph):
    graph.update_node("3", {"Height": 180})
    with pytest.raises(FilterError):
        filter_graph(graph, "Height > tall")


def test_filter_compares_date(graph):
    assert ids(filter_graph(graph, "Born >= 2000-01-01").nodes) == ["1"]
    assert ids(filter_graph(graph, "Born < 2000-01-01").nodes) == []


def test_filter_compares_str(graph):
    assert ids(filter_graph(graph, "Name == Nina").nodes) == ["2"]
    assert ids(filter_graph(graph, "City == Novi Sad").nodes) == ["4"]


def test_filter_works_without_spaces(graph):
    assert ids(filter_graph(graph, "Age>=25").nodes) == ["1", "2"]


def test_filter_leaves_out_nodes_without_attribute(graph):
    assert "4" not in ids(filter_graph(graph, "Age > 0").nodes)


def test_filter_unknown_attribute_returns_empty_graph(graph):
    result = filter_graph(graph, "Weight > 10")
    assert result.nodes == [] and result.edges == []


@pytest.mark.parametrize("query", ["Age > abc", "Age > 25.5", "Height > tall", "Born > 1.5.2000"])
def test_filter_value_of_wrong_type_raises(graph, query):
    with pytest.raises(FilterError):
        filter_graph(graph, query)


def test_filter_invalid_query_raises(graph):
    with pytest.raises(FilterError):
        filter_graph(graph, "Age 25")


def test_filter_keeps_only_edges_between_matching_nodes(graph):
    assert ids(filter_graph(graph, "Age >= 25").edges) == ["e1"]


def test_filter_does_not_change_original_graph(graph):
    filter_graph(graph, "Age > 20")
    assert len(graph.nodes) == 4 and len(graph.edges) == 4


def test_filter_then_search(graph):
    assert ids(search(filter_graph(graph, "Age > 20"), "nin").nodes) == ["2"]


def test_search_then_filter(graph):
    assert ids(filter_graph(search(graph, "anj"), "Age < 30").nodes) == ["1"]


def test_filter_can_be_chained(graph):
    result = filter_graph(filter_graph(graph, "Age > 10"), "Height > 170")
    assert ids(result.nodes) == ["2"]
