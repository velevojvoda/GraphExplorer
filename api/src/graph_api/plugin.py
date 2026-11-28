"""Plugin contracts that every Data source and Visualizer plugin must implement.

The platform depends only on these abstract classes, never on concrete
plugins. A new plugin is added by subclassing one of them and registering
it under an entry point group, without changing the platform.
"""

from __future__ import annotations
from abc import ABC, abstractmethod

from graph_api.model import Graph


class DataSourcePlugin(ABC):
    """A plugin that reads a data source and builds a graph from it.

    Example::

        class JsonDataSource(DataSourcePlugin):
            def identifier(self): return "json"
            def name(self): return "JSON file"
            def parameters(self): return ["file_path"]
            def load(self, **params): ...
    """

    @abstractmethod
    def identifier(self) -> str:
        """Return a short unique id of the plugin, e.g. ``"json"``."""

    @abstractmethod
    def name(self) -> str:
        """Return a readable name shown to the user, e.g. ``"JSON file"``."""

    @abstractmethod
    def parameters(self) -> list[str]:
        """Return the names of the input parameters the user must enter.

        For a local file this is usually ``["file_path"]``.
        """

    @abstractmethod
    def load(self, **params: str) -> Graph:
        """Read the data source and return a new graph.

        :param params: A value for every name returned by :meth:`parameters`.
        :return: The graph built from the data source.
        """


class VisualizerPlugin(ABC):
    """A plugin that turns a graph into an HTML string.

    The platform inserts the returned HTML into the web page.

    Example::

        class SimpleVisualizer(VisualizerPlugin):
            def identifier(self): return "simple"
            def name(self): return "Simple"
            def render(self, graph): return "<svg>...</svg>"
    """

    @abstractmethod
    def identifier(self) -> str:
        """Return a short unique id of the plugin, e.g. ``"simple"``."""

    @abstractmethod
    def name(self) -> str:
        """Return a readable name shown to the user, e.g. ``"Simple"``."""

    @abstractmethod
    def render(self, graph: Graph) -> str:
        """Return the HTML that draws the given graph.

        :param graph: The graph to draw. It is not changed.
        :return: HTML (with CSS and JS if needed) as a string.
        """