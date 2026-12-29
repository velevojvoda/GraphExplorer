"""Communication between the platform and its Data source and Visualizer plugins."""

from __future__ import annotations
from pathlib import PurePath
from typing import Iterable

from graph_api import DataSourcePlugin, Graph, VisualizerPlugin
from graph_platform.workspace import Workspace


class PlatformError(Exception):
    """Base class for all errors raised by the platform."""


class PluginNotFoundError(PlatformError):
    """Raised when no plugin with the given identifier is registered."""


class GraphNotLoadedError(PlatformError):
    """Raised when a graph is rendered before any graph is loaded."""

class WorkspaceNotFoundError(PlatformError):
    """Raised when no workspace with the given id is open."""

class Platform:
    """Loads a graph through a Data source plugin and draws it with a Visualizer plugin.

    The platform does not find plugins itself; it gets them from outside,
    usually from :class:`PluginManager`::

        manager = PluginManager()
        platform = Platform(manager.data_sources, manager.visualizers)
        platform.load_graph("json", file_path="data.json")
        html = platform.render("simple")

    Raises ValueError if two plugins of the same kind have the same identifier.
    """

    def __init__(
        self,
        data_sources: Iterable[DataSourcePlugin],
        visualizers: Iterable[VisualizerPlugin],
    ):
        self._data_sources: dict[str, DataSourcePlugin] = _by_identifier(data_sources)
        self._visualizers: dict[str, VisualizerPlugin] = _by_identifier(visualizers)
        self._workspaces: dict[int, Workspace] = {}
        self._active_id: int | None = None
        self._last_id = 0

    @property
    def data_sources(self):
        """All Data source plugins, in the order they were given (a copy of the list)."""
        return list(self._data_sources.values())

    @property
    def visualizers(self):
        """All Visualizer plugins, in the order they were given (a copy of the list)."""
        return list(self._visualizers.values())

    @property
    def workspaces(self) -> list[Workspace]:
        """All open workspaces, in the order they were opened (a copy of the list)."""
        return list(self._workspaces.values())

    @property
    def active_workspace(self) -> Workspace | None:
        """The workspace that is drawn, or None if no workspace is open."""
        return self._workspaces.get(self._active_id)

    @property
    def graph(self) -> Graph | None:
        """The original graph of the active workspace, or None if no workspace is open."""
        workspace = self.active_workspace
        return workspace.graph if workspace else None

    def load_graph(self, data_source_id: str, **params: str) -> Graph:
        """Load a graph with a Data source plugin and return it

        The graph is opened in a new workspace, which becomes the active one.

        :param data_source_id: The identifier of the Data source plugin.
        :param params: A value for every name returned by the plugin's ``parameters()``.
        :return: The loaded graph.

        Raises PluginNotFoundError if there is no such Data source plugin.
        Raises ValueError if a required parameter is missing.
        Raises TypeError if the plugin does not return a Graph. """
        plugin = _find(self._data_sources, data_source_id, "Data source")
        missing = [name for name in plugin.parameters() if name not in params]
        if missing:
            raise ValueError(
                f"Data source '{data_source_id}' is missing parameters: {', '.join(missing)}"
            )
        graph = plugin.load(**params)
        if not isinstance(graph, Graph):
            raise TypeError(
                f"Data source '{data_source_id}' returned "
                f"{type(graph).__name__} instead of Graph"
            )
        self._last_id += 1
        self._workspaces[self._last_id] = Workspace(
            self._last_id, _workspace_name(plugin, params), graph
        )
        self._active_id = self._last_id
        return graph

    def select_workspace(self, workspace_id: int) -> None:
        """Make an open workspace the active one.

        Raises WorkspaceNotFoundError if there is no such workspace.
        """
        self._check_workspace(workspace_id)
        self._active_id = workspace_id

    def close_workspace(self, workspace_id: int) -> None:
        """Close a workspace. If it was active, the last opened one becomes active.

        Raises WorkspaceNotFoundError if there is no such workspace.
        """
        self._check_workspace(workspace_id)
        del self._workspaces[workspace_id]
        if workspace_id == self._active_id:
            self._active_id = next(reversed(self._workspaces), None)

    def render(self, visualizer_id: str) -> str:
        """Draw the active workspace with a Visualizer plugin and return the HTML.

        Only the nodes that match its searches and filters are drawn.

        :param visualizer_id: The identifier of the Visualizer plugin.
        :return: The HTML returned by the plugin.

        Raises PluginNotFoundError if there is no such Visualizer plugin.
        Raises GraphNotLoadedError if no graph is loaded yet. """
        plugin = _find(self._visualizers, visualizer_id, "Visualizer")
        workspace = self.active_workspace
        if workspace is None:
            raise GraphNotLoadedError("No graph is loaded; call load_graph first")
        return plugin.render(workspace.view)

    def _check_workspace(self, workspace_id: int) -> None:
        """Raise WorkspaceNotFoundError if the workspace is not open."""
        if workspace_id not in self._workspaces:
            raise WorkspaceNotFoundError(f"Workspace {workspace_id} is not open")

def _workspace_name(plugin: DataSourcePlugin, params: dict[str, str]) -> str:
    """Return the end of the first parameter, e.g. the file name, or the plugin name."""
    names = plugin.parameters()
    return (PurePath(params[names[0]]).name if names else "") or plugin.name()

def _by_identifier(plugins: Iterable) -> dict:
    """Return the plugins in a dict keyed by their identifier.

    Raises ValueError if two plugins have the same identifier. """
    result = {}
    for plugin in plugins:
        identifier = plugin.identifier()
        if identifier in result:
            raise ValueError(f"Two plugins have the same identifier '{identifier}'")
        result[identifier] = plugin
    return result


def _find(plugins: dict, identifier: str, kind: str):
    """Return the plugin with identifier.

    Raises PluginNotFoundError if there is no such plugin. """
    try:
        return plugins[identifier]
    except KeyError:
        available = ", ".join(plugins) or "none"
        raise PluginNotFoundError(
            f"{kind} plugin '{identifier}' does not exist (available: {available})"
        ) from None
