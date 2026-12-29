"""Tests for the communication: platform -> data source -> platform -> visualizer -> platform.

The stub plugins below are fake plugins that only record how the platform
calls them, so the tests do not depend on any real plugin.
"""

import pytest

from graph_api import DataSourcePlugin, Edge, Graph, Node, VisualizerPlugin
from graph_platform import GraphNotLoadedError, Platform, PluginNotFoundError, WorkspaceNotFoundError

def sample_graph():
    g = Graph()
    g.add_node(Node("1", {"Name": "Anja"}))
    g.add_node(Node("2", {"Name": "Nina"}))
    g.add_edge(Edge("e1", "1", "2"))
    return g


class StubDataSource(DataSourcePlugin):
    """Returns a fixed graph and records the parameters of every load call."""

    def __init__(self, identifier="stub", graph=None, parameters=("file_path",)):
        self._identifier = identifier
        self._parameters = list(parameters)
        self.graph = graph if graph is not None else sample_graph()
        self.calls = []

    def identifier(self):
        return self._identifier

    def name(self):
        return "Stub data source"

    def parameters(self):
        return self._parameters

    def load(self, **params):
        self.calls.append(params)
        return self.graph


class StubVisualizer(VisualizerPlugin):
    """Returns simple HTML and records every graph it receives."""

    def __init__(self, identifier="stub"):
        self._identifier = identifier
        self.received = []

    def identifier(self):
        return self._identifier

    def name(self):
        return "Stub visualizer"

    def render(self, graph):
        self.received.append(graph)
        return f"<p>{self._identifier}: {len(graph.nodes)} nodes, {len(graph.edges)} edges</p>"


@pytest.fixture
def data_source():
    return StubDataSource()


@pytest.fixture
def visualizer():
    return StubVisualizer()


@pytest.fixture
def platform(data_source, visualizer):
    return Platform([data_source], [visualizer])


def test_platform_keeps_given_plugins(platform, data_source, visualizer):
    assert platform.data_sources == [data_source]
    assert platform.visualizers == [visualizer]
    assert platform.graph is None


def test_plugins_with_same_identifier_raise():
    with pytest.raises(ValueError):
        Platform([StubDataSource("x"), StubDataSource("x")], [])
    with pytest.raises(ValueError):
        Platform([], [StubVisualizer("x"), StubVisualizer("x")])


def test_load_graph_passes_params_to_data_source(platform, data_source):
    platform.load_graph("stub", file_path="data.json")
    assert data_source.calls == [{"file_path": "data.json"}]


def test_load_graph_keeps_and_returns_graph(platform, data_source):
    graph = platform.load_graph("stub", file_path="data.json")
    assert graph is data_source.graph
    assert platform.graph is data_source.graph


def test_load_graph_unknown_data_source_raises(platform, data_source):
    with pytest.raises(PluginNotFoundError):
        platform.load_graph("missing", file_path="data.json")
    assert data_source.calls == []


def test_load_graph_missing_parameter_raises(platform, data_source):
    with pytest.raises(ValueError):
        platform.load_graph("stub")
    assert data_source.calls == []


def test_load_graph_not_returning_graph_raises(visualizer):
    platform = Platform([StubDataSource(graph="not a graph")], [visualizer])
    with pytest.raises(TypeError):
        platform.load_graph("stub", file_path="data.json")
    assert platform.graph is None


def test_new_load_makes_its_graph_active(visualizer):
    first, second = StubDataSource("first"), StubDataSource("second", graph=Graph())
    platform = Platform([first, second], [visualizer])
    platform.load_graph("first", file_path="a.json")
    platform.load_graph("second", file_path="b.json")
    assert platform.graph is second.graph


def test_render_passes_loaded_graph_to_visualizer(platform, data_source, visualizer):
    platform.load_graph("stub", file_path="data.json")
    platform.render("stub")
    assert visualizer.received == [data_source.graph]


def test_render_returns_visualizer_html(platform):
    platform.load_graph("stub", file_path="data.json")
    assert platform.render("stub") == "<p>stub: 2 nodes, 1 edges</p>"


def test_render_without_graph_raises(platform, visualizer):
    with pytest.raises(GraphNotLoadedError):
        platform.render("stub")
    assert visualizer.received == []


def test_render_unknown_visualizer_raises(platform):
    platform.load_graph("stub", file_path="data.json")
    with pytest.raises(PluginNotFoundError):
        platform.render("missing")


def test_same_graph_can_be_drawn_by_every_visualizer(data_source):
    simple, block = StubVisualizer("simple"), StubVisualizer("block")
    platform = Platform([data_source], [simple, block])
    platform.load_graph("stub", file_path="data.json")

    assert platform.render("simple").startswith("<p>simple:")
    assert platform.render("block").startswith("<p>block:")
    assert simple.received == block.received == [data_source.graph]

def workspace_ids(platform):
    return [w.id for w in platform.workspaces]


@pytest.fixture
def three_workspaces(platform):
    """A platform with three open workspaces; the last one is active."""
    for name in ("a.json", "b.json", "c.json"):
        platform.load_graph("stub", file_path=name)
    return platform


def test_every_load_opens_new_active_workspace(three_workspaces):
    assert workspace_ids(three_workspaces) == [1, 2, 3]
    assert three_workspaces.active_workspace.id == 3


def test_failed_load_does_not_open_workspace(platform):
    with pytest.raises(ValueError):
        platform.load_graph("stub")
    assert platform.workspaces == []
    assert platform.active_workspace is None


@pytest.mark.parametrize(
    "parameters, params, expected",
    [
        (["file_path"], {"file_path": "folder/data.json"}, "data.json"),
        (["file_path"], {"file_path": ""}, "Stub data source"),
        ([], {}, "Stub data source"),
    ],
)
def test_workspace_name(visualizer, parameters, params, expected):
    platform = Platform([StubDataSource(parameters=parameters)], [visualizer])
    platform.load_graph("stub", **params)
    assert platform.active_workspace.name == expected


def test_render_draws_only_nodes_that_match_queries(platform, visualizer):
    platform.load_graph("stub", file_path="data.json")
    platform.active_workspace.search("anja")
    assert platform.render("stub") == "<p>stub: 1 nodes, 0 edges</p>"
    assert len(platform.graph.nodes) == 2


def test_workspaces_keep_their_own_queries(three_workspaces):
    three_workspaces.active_workspace.search("anja")
    three_workspaces.select_workspace(1)
    assert three_workspaces.active_workspace.queries == []
    three_workspaces.select_workspace(3)
    assert len(three_workspaces.active_workspace.queries) == 1


@pytest.mark.parametrize("closed, active", [(1, 3), (3, 2)])
def test_close_workspace(three_workspaces, closed, active):
    three_workspaces.close_workspace(closed)
    assert closed not in workspace_ids(three_workspaces)
    assert three_workspaces.active_workspace.id == active


def test_close_last_workspace(platform):
    platform.load_graph("stub", file_path="data.json")
    platform.close_workspace(1)
    assert platform.active_workspace is None and platform.graph is None


def test_id_of_closed_workspace_is_not_used_again(platform):
    platform.load_graph("stub", file_path="a.json")
    platform.close_workspace(1)
    platform.load_graph("stub", file_path="b.json")
    assert workspace_ids(platform) == [2]


def test_unknown_workspace_raises(platform):
    with pytest.raises(WorkspaceNotFoundError):
        platform.select_workspace(1)
    with pytest.raises(WorkspaceNotFoundError):
        platform.close_workspace(1)