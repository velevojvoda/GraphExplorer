"""Finds the Data source and Visualizer plugins installed in the environment."""

from __future__ import annotations
from importlib.metadata import entry_points

from graph_api import DataSourcePlugin, VisualizerPlugin

DATA_SOURCE_GROUP = "graph_explorer.data_sources"
VISUALIZER_GROUP = "graph_explorer.visualizers"


class PluginManager:
    """Loads all plugins registered under the graph_explorer entry point groups.

    A plugin package registers itself in its pyproject.toml, for example::

        [project.entry-points."graph_explorer.data_sources"]
        json = "json_data_source.plugin:JsonDataSource"

    Plugins are found when the manager is created. A plugin installed
    later is found only by a new manager.

    Raises TypeError if a registered class does not implement the
    expected plugin class.
    """

    def __init__(self):
        self.data_sources: list[DataSourcePlugin] = _load(DATA_SOURCE_GROUP, DataSourcePlugin)
        self.visualizers: list[VisualizerPlugin] = _load(VISUALIZER_GROUP, VisualizerPlugin)


def _load(group: str, base: type) -> list:
    """Create one object of every plugin class registered under group.

    :param group: The entry point group to read.
    :param base: The plugin class every loaded object must be an instance of.
    :return: The plugins, sorted by their identifier.
    """
    plugins = []
    for entry_point in entry_points(group=group):
        plugin_class = entry_point.load()
        plugin = plugin_class()
        if not isinstance(plugin, base):
            raise TypeError(
                f"Plugin '{entry_point.name}' in group '{group}' "
                f"must be a {base.__name__}"
            )
        plugins.append(plugin)
    plugins.sort(key=lambda plugin: plugin.identifier())
    return plugins