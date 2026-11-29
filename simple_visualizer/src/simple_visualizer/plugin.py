"""Simple visualizer plugin."""

from __future__ import annotations

from graph_api import Graph, VisualizerPlugin


class SimpleVisualizer(VisualizerPlugin):
    """Draws every node as a simple shape with its id.

    For now it returns a short placeholder; drawing is added in a separate issue.
    """

    def identifier(self) -> str:
        return "simple"

    def name(self) -> str:
        return "Simple"

    def render(self, graph: Graph) -> str:
        return f"<div>{len(graph.nodes)} nodes, {len(graph.edges)} edges</div>"