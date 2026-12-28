"""Django configuration of the web page."""

from django.apps import AppConfig

from graph_platform import Platform, PluginManager


class GraphPlatformConfig(AppConfig):
    """Keeps one platform, with all installed plugins, while the server runs."""

    name = "graph_platform.web"
    label = "graph_platform"

    def ready(self):
        """Find the installed plugins and create the platform."""
        manager = PluginManager()
        self.platform = Platform(manager.data_sources, manager.visualizers)