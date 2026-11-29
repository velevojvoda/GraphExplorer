"""Core platform: graph management, search, filtering, and communication with plugins."""

from graph_platform.query import search
from graph_platform.plugin_manager import PluginManager

__all__ = ["search", "PluginManager"]