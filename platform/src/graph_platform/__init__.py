"""Core platform: graph management, search, filtering, and communication with plugins."""

from graph_platform.query import search
from graph_platform.plugin_manager import PluginManager
from graph_platform.platform import (
    GraphNotLoadedError,
    Platform,
    PlatformError,
    PluginNotFoundError,
)

__all__ = [
    "search",
    "PluginManager",
    "Platform",
    "PlatformError",
    "PluginNotFoundError",
    "GraphNotLoadedError",
]