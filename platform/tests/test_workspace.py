"""Tests for the workspace: one graph with its active searches and filters."""

import pytest

from graph_api import Edge, Graph, Node
from graph_platform import FilterError, Query, Workspace


@pytest.fixture
def workspace():
    g = Graph()
    g.add_node(Node("1", {"Name": "Anja", "Age": 25}))
    g.add_node(Node("2", {"Name": "Nina", "Age": 30}))
    g.add_node(Node("3", {"Name": "Tanja", "Age": 35}))
    g.add_edge(Edge("e1", "1", "2"))
    g.add_edge(Edge("e2", "1", "3"))
    return Workspace(1, "test", g)


def shown(workspace):
    return [node.id for node in workspace.view.nodes]


def test_new_workspace_shows_original_graph(workspace):
    assert workspace.queries == []
    assert workspace.view is workspace.graph


def test_queries_are_applied_one_after_another(workspace):
    workspace.search(" anj ")
    assert shown(workspace) == ["1", "3"]
    workspace.filter("Age > 25")
    assert shown(workspace) == ["3"]
    assert workspace.queries == [Query("search", "anj"), Query("filter", "Age > 25")]


def test_queries_do_not_change_original_graph(workspace):
    workspace.filter("Age > 30")
    assert len(workspace.graph.nodes) == 3 and len(workspace.graph.edges) == 2


def test_remove_query_keeps_the_others(workspace):
    workspace.search("anj")
    workspace.filter("Age > 25")
    workspace.remove_query(0)
    assert shown(workspace) == ["2", "3"]


@pytest.mark.parametrize("position", [-1, 1])
def test_remove_missing_query_raises(workspace, position):
    workspace.search("anj")
    with pytest.raises(ValueError):
        workspace.remove_query(position)
    assert len(workspace.queries) == 1


def test_reset_shows_original_graph(workspace):
    workspace.search("anj")
    workspace.filter("Age > 25")
    workspace.reset()
    assert workspace.view is workspace.graph


@pytest.mark.parametrize("text", ["Age", "Age > abc"])
def test_invalid_filter_is_not_added(workspace, text):
    with pytest.raises(FilterError):
        workspace.filter(text)
    assert workspace.queries == []


def test_empty_query_is_not_added(workspace):
    with pytest.raises(ValueError):
        workspace.search("  ")
    with pytest.raises(ValueError):
        workspace.filter("")
    assert workspace.queries == []


def test_view_follows_changes_of_original_graph(workspace):
    workspace.filter("Age > 30")
    workspace.graph.update_node("1", {"Age": 40})
    workspace.graph.add_node(Node("4", {"Age": 50}))
    assert shown(workspace) == ["1", "3", "4"]