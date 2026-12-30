"""Django configuration of the web page."""

from django.apps import AppConfig

from graph_platform import Platform, PluginManager, Terminal


class GraphPlatformConfig(AppConfig):
    """Keeps one platform, with all installed plugins, and its terminal while the server runs."""

    name = "graph_platform.web"
    label = "graph_platform"

    def ready(self):
        """Find the installed plugins and create the platform and its terminal."""
        manager = PluginManager()
        self.platform = Platform(manager.data_sources, manager.visualizers)
        self.terminal = Terminal(self.platform)
