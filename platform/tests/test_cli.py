"""Tests for the terminal commands."""

from datetime import date

import pytest

from graph_platform import CommandError, Platform, Terminal, parse_command
from graph_platform.cli import Clear, CreateEdge, CreateNode, DeleteNode, EditNode, FilterGraph
from test_platform import StubDataSource


@pytest.fixture
def platform():
    platform = Platform([StubDataSource()], [])
    platform.load_graph("stub", file_path="data.json")
    return platform


@pytest.fixture
def graph(platform):
    return platform.graph


@pytest.fixture
def run(platform):
    """Return a function that runs a command and returns its output; it must succeed."""
    terminal = Terminal(platform)

    def run_line(line):
        entry = terminal.run(line)
        assert not entry.failed, entry.output
        return entry.output

    return run_line


def shown(platform):
    return [node.id for node in platform.active_workspace.view.nodes]


def test_commands_from_specification(platform, graph, run):
    run("clear")
    run("create node --id=1 --property Name=Alice --property Age=25 --property Height=160")
    run("create node --id=2 --property Name=Tom --property Age=30 --property Height=175")
    run("create edge --id=1 --property Name=Siblings  1 2   # nodes are referenced by id")
    run("edit node --id=2 --property Age=40")
    assert graph.get_node("2").attributes == {"Name": "Tom", "Age": 40, "Height": 175}
    assert graph.get_edge("1").attributes == {"Name": "Siblings"}
    run("filter 'Age>30 && Height>=150'")
    assert shown(platform) == ["2"]
    run("search 'Name=Tom'")
    assert shown(platform) == ["2"]


@pytest.mark.parametrize(
    "line, command",
    [
        ("create node --id=1", CreateNode("1", {})),
        ("create node --id 1 --property=Age=25", CreateNode("1", {"Age": 25})),
        ("create node --id=1 --property Name='Ana Ilic'", CreateNode("1", {"Name": "Ana Ilic"})),
        ("create node --id=1 --property Color=a#b", CreateNode("1", {"Color": "a#b"})),
        ("create edge 1 2 --id=e1", CreateEdge("e1", "1", "2", {})),
        ("edit node --id=1 --property Born=2000-05-01", EditNode("1", {"Born": date(2000, 5, 1)})),
        ("delete node --id=1", DeleteNode("1")),
        ("filter Age > 30", FilterGraph("Age > 30")),
        ("clear", Clear()),
    ],
)
def test_parse_command(line, command):
    assert parse_command(line) == command


@pytest.mark.parametrize(
    "line, message",
    [
        ("", "empty"),
        ("# only a comment", "empty"),
        ("draw", "Unknown command 'draw'"),
        ("create", "create node"),
        ("create graph", "create node"),
        ("create node", "--id is missing"),
        ("create node --id", "--id is missing"),
        ("create node --id=1 --id=2", "twice"),
        ("create node --id=1 --color=red", "Unknown option '--color'"),
        ("create node --id=1 --property Name", "Invalid property"),
        ("create node --id=1 2", "Unexpected argument '2'"),
        ("create edge --id=1 2", "exactly two nodes"),
        ("edit node --id=1", "at least one --property"),
        ("delete node --id=1 --property Age=3", "cannot be used with delete"),
        ("filter", "needs a text"),
        ("clear all", "takes no arguments"),
        ("search 'Ana", "No closing quotation"),
    ],
)
def test_invalid_command_raises(line, message):
    with pytest.raises(CommandError, match=message):
        parse_command(line)


def test_edge_can_be_changed_and_deleted(graph, run):
    run("edit edge --id=e1 --property Name=Friends")
    assert graph.get_edge("e1").attributes == {"Name": "Friends"}
    run("delete edge --id=e1")
    assert graph.edges == []


def test_connected_node_can_be_deleted_only_after_its_edges(platform, graph, run):
    entry = Terminal(platform).run("delete node --id=1")
    assert entry.failed and "still has edges" in entry.output
    assert graph.has_node("1")
    run("delete edge --id=e1")
    run("delete node --id=1")
    assert not graph.has_node("1")


@pytest.mark.parametrize(
    "line, message",
    [
        ("create node --id=1", "already exists"),
        ("edit node --id=9 --property Age=1", "does not exist"),
        ("create edge --id=e2 1 9", "does not exist"),
        ("delete edge --id=e9", "does not exist"),
        ("filter Age", "Invalid filter"),
    ],
)
def test_failed_command_does_not_change_workspace(platform, graph, line, message):
    entry = Terminal(platform).run(line)
    assert entry.failed and message in entry.output
    assert (len(graph.nodes), len(graph.edges)) == (2, 1)
    assert platform.active_workspace.queries == []


def test_filter_with_one_invalid_condition_applies_none(platform, run):
    run("search a")
    entry = Terminal(platform).run("filter 'Name==Anja && Name'")
    assert entry.failed
    assert [query.text for query in platform.active_workspace.queries] == ["a"]


def test_search_in_one_attribute(platform, run):
    run("create node --id=3 --property City=Anja")
    assert run("search Anja") == "Showing 2 of 3 nodes."
    run("reset")
    assert run("search Name=Anja") == "Showing 1 of 3 nodes."
    assert shown(platform) == ["1"]


def test_reset_shows_original_graph(platform, run):
    run("search Anja")
    run("reset")
    assert shown(platform) == ["1", "2"]


def test_clear_deletes_graph_and_queries(platform, graph, run):
    run("search Anja")
    run("clear")
    assert graph.nodes == [] and graph.edges == []
    assert platform.active_workspace.queries == []


def test_commands_change_only_active_workspace():
    first, second = StubDataSource("first"), StubDataSource("second")
    platform = Platform([first, second], [])
    platform.load_graph("first", file_path="a.json")
    platform.load_graph("second", file_path="b.json")
    platform.select_workspace(1)
    assert not Terminal(platform).run("create node --id=3").failed
    assert first.graph.has_node("3")
    assert not second.graph.has_node("3")


def test_command_without_graph_fails_but_help_works():
    terminal = Terminal(Platform([], []))
    assert terminal.run("clear").output == "Load a graph first"
    assert "create node" in terminal.run("help").output


def test_history_keeps_lines_and_outputs(platform):
    terminal = Terminal(platform)
    terminal.run(" search Anja ")
    terminal.run("draw")
    assert [(entry.line, entry.failed) for entry in terminal.history] == [
        ("search Anja", False),
        ("draw", True),
    ]


def test_whole_number_can_be_added_while_decimal_filter_is_active(platform, run):
    run("edit node --id=1 --property Height=1.75")
    run("filter 'Height > 1.5'")
    run("create node --id=3 --property Height=2")
    assert shown(platform) == ["1", "3"]
