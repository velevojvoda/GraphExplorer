"""JSON data source plugin."""

from __future__ import annotations

from graph_api import DataSourcePlugin, Graph


class JsonDataSource(DataSourcePlugin):
    """Builds a graph from a JSON file.

    For now it returns an empty graph; JSON parsing is added in a separate issue.
    """

    def identifier(self) -> str:
        return "json"

    def name(self) -> str:
        return "JSON file"

    def parameters(self) -> list[str]:
        return ["file_path"]

    def load(self, **params: str) -> Graph:
        return Graph()