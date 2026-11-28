"""Tests for the plugin contracts in graph_api.plugin."""

import pytest

from graph_api import DataSourcePlugin, Graph, Node, VisualizerPlugin


class CompleteDataSource(DataSourcePlugin):
    def identifier(self):
        return "complete"

    def name(self):
        return "Complete data source"

    def parameters(self):
        return ["file_path"]

    def load(self, **params):
        graph = Graph()
        graph.add_node(Node("1", {"path": params["file_path"]}))
        return graph


class CompleteVisualizer(VisualizerPlugin):
    def identifier(self):
        return "complete"

    def name(self):
        return "Complete visualizer"

    def render(self, graph):
        return f"<p>{len(graph.nodes)} nodes</p>"


def test_data_source_plugin_cannot_be_instantiated():
    with pytest.raises(TypeError):
        DataSourcePlugin()


def test_visualizer_plugin_cannot_be_instantiated():
    with pytest.raises(TypeError):
        VisualizerPlugin()


def test_data_source_without_load_cannot_be_instantiated():
    class NoLoad(DataSourcePlugin):
        def identifier(self):
            return "x"

        def name(self):
            return "x"

        def parameters(self):
            return []

    with pytest.raises(TypeError):
        NoLoad()


def test_visualizer_without_render_cannot_be_instantiated():
    class NoRender(VisualizerPlugin):
        def identifier(self):
            return "x"

        def name(self):
            return "x"

    with pytest.raises(TypeError):
        NoRender()


def test_complete_data_source_loads_graph():
    plugin = CompleteDataSource()

    graph = plugin.load(file_path="data.json")

    assert plugin.parameters() == ["file_path"]
    assert graph.get_node("1").attributes["path"] == "data.json"


def test_complete_visualizer_renders_html_string():
    graph = Graph()
    graph.add_node(Node("1"))

    html = CompleteVisualizer().render(graph)

    assert html == "<p>1 nodes</p>"