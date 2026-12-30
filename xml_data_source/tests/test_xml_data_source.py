"""Tests for the XML data source plugin."""

from datetime import date
from pathlib import Path

import pytest

from graph_api import DataSourcePlugin
from xml_data_source.builder import convert_value
from xml_data_source.plugin import XmlDataSource

EXAMPLES = Path(__file__).parent.parent / "examples"


@pytest.fixture
def load(tmp_path):
    """Return a function that writes text to a file and loads it with the plugin."""

    def load_text(text):
        file = tmp_path / "data.xml"
        file.write_text(text, encoding="utf-8")
        return XmlDataSource().load(file_path=str(file))

    return load_text


def connections(graph):
    return {(edge.source, edge.target) for edge in graph.edges}


def has_cycle(graph):
    """Remove nodes without incoming edges until none are left; a cycle remains."""
    incoming = {node.id: 0 for node in graph.nodes}
    for edge in graph.edges:
        incoming[edge.target] += 1
    free = [node_id for node_id, count in incoming.items() if count == 0]
    removed = 0
    while free:
        removed += 1
        for neighbor in graph.neighbors(free.pop()):
            incoming[neighbor.id] -= 1
            if incoming[neighbor.id] == 0:
                free.append(neighbor.id)
    return removed < len(graph.nodes)


def test_plugin_description():
    plugin = XmlDataSource()
    assert isinstance(plugin, DataSourcePlugin)
    assert plugin.identifier() == "xml"
    assert plugin.parameters() == ["file_path"]


def test_nested_elements_become_connected_nodes(load):
    graph = load("<a><b><c><x>1</x></c></b></a>")
    assert [node.id for node in graph.nodes] == ["a_1", "b_1", "c_1"]
    assert connections(graph) == {("a_1", "b_1"), ("b_1", "c_1")}
    assert graph.directed


def test_elements_with_only_text_become_attributes(load):
    graph = load("<person><name>Alice</name><age>25</age></person>")
    assert len(graph.nodes) == 1
    assert graph.nodes[0].attributes == {"tag": "person", "name": "Alice", "age": 25}


def test_repeated_elements_keep_all_values(load):
    graph = load("<person><phone>11</phone><phone>22</phone></person>")
    assert graph.nodes[0].attributes == {"tag": "person", "phone": 11, "phone_2": 22}


def test_xml_attributes_become_node_attributes(load):
    graph = load('<city id="c1" name="Novi Sad"><zip>21000</zip></city>')
    assert graph.get_node("c1").attributes == {
        "tag": "city", "id": "c1", "name": "Novi Sad", "zip": 21000
    }


def test_element_without_children_is_never_a_node(load):
    graph = load('<item><price currency="EUR">25</price><size width="3"/><note/></item>')
    assert len(graph.nodes) == 1
    assert graph.nodes[0].attributes == {
        "tag": "item", "price": 25, "price_currency": "EUR", "size_width": 3, "note": ""
    }


def test_text_next_to_children_is_kept(load):
    graph = load("<p>Hello <b>big</b> world</p>")
    assert graph.nodes[0].attributes == {"tag": "p", "text": "Hello world", "b": "big"}


def test_namespace_is_removed_from_names(load):
    graph = load('<a xmlns="http://example.com"><b>1</b></a>')
    assert graph.get_node("a_1").attributes == {"tag": "a", "b": 1}


def test_repeated_id_gets_generated_node_id(load):
    graph = load('<r><a id="1"><x>1</x></a><b id="1"><x>2</x></b></r>')
    assert [node.id for node in graph.nodes] == ["r_1", "1", "b_1"]


def test_generated_id_does_not_repeat_existing_id(load):
    graph = load('<r><a><x>1</x></a><b id="a_1"><x>2</x></b></r>')
    assert [node.id for node in graph.nodes] == ["r_1", "a_2", "a_1"]


def test_reference_by_id_makes_cycle(load):
    graph = load(
        '<r><p id="1"><friend reference="2"/></p><p id="2"><friend reference="1"/></p></r>'
    )
    assert {("1", "2"), ("2", "1")} <= connections(graph)
    assert len(graph.nodes) == 3
    assert has_cycle(graph)


@pytest.mark.parametrize("path", ["../../b[2]", "/r/b[2]", "./../../b[2]"])
def test_reference_by_path(load, path):
    graph = load(f'<r><a><to reference="{path}"/></a><b><x>1</x></b><b><x>2</x></b></r>')
    assert ("a_1", "b_2") in connections(graph)


def test_reference_to_parent(load):
    graph = load('<r><a><up reference="../.."/></a></r>')
    assert connections(graph) == {("r_1", "a_1"), ("a_1", "r_1")}


def test_reference_to_element_without_children_is_ordinary_attribute(load):
    graph = load('<r><a><to reference="../../b"/></a><b>5</b></r>')
    assert graph.get_node("a_1").attributes == {"tag": "a", "to_reference": "../../b"}
    assert connections(graph) == {("r_1", "a_1")}


def test_link_attributes_become_edge_attributes(load):
    graph = load('<r><p id="1"><friend reference="2" since="2020-05-01"/></p><p id="2"><x>1</x></p></r>')
    edge = next(edge for edge in graph.edges if edge.source == "1")
    assert edge.attributes == {"name": "friend", "since": date(2020, 5, 1)}


def test_element_with_children_and_reference_keeps_both_edges(load):
    graph = load('<r><a reference="b1"><x>1</x></a><b id="b1"><x>1</x></b></r>')
    assert connections(graph) == {("r_1", "a_1"), ("a_1", "b1"), ("r_1", "b1")}


@pytest.mark.parametrize("reference", ["missing", "../b[9]", "../../../..", "/x/b", "/", "http://a.b/c"])
def test_unknown_reference_is_ordinary_attribute(load, reference):
    graph = load(f'<r><a reference="{reference}"><x>1</x></a><b><x>1</x></b></r>')
    assert graph.get_node("a_1").attributes == {"tag": "a", "reference": reference, "x": 1}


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


def test_very_deep_document(load):
    graph = load("<a>" * 5000 + "<x>1</x>" + "</a>" * 5000)
    assert len(graph.nodes) == 5000


def test_missing_file_raises_clear_error():
    with pytest.raises(ValueError, match="Cannot read file 'missing.xml'"):
        XmlDataSource().load(file_path="missing.xml")


@pytest.mark.parametrize("text", ["", "not xml", "<a><b></a>"])
def test_invalid_xml_raises_clear_error(load, text):
    with pytest.raises(ValueError, match="is not valid XML"):
        load(text)


@pytest.mark.parametrize(
    "name, cyclic, minimum",
    [("company.xml", False, 200), ("social_network.xml", True, 200), ("persons.xml", True, 7)],
)
def test_examples(name, cyclic, minimum):
    graph = XmlDataSource().load(file_path=str(EXAMPLES / name))
    assert len(graph.nodes) >= minimum
    assert has_cycle(graph) is cyclic
