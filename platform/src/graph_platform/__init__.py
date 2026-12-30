"""Core platform: graph management, search, filtering, and communication with plugins."""

from graph_platform.query import filter_graph, search
from graph_platform.filter_parser import FilterCondition, FilterError, parse_filter
from graph_platform.plugin_manager import PluginManager
from graph_platform.platform import (
    GraphNotLoadedError,
    Platform,
    PlatformError,
    PluginNotFoundError,
    WorkspaceNotFoundError,
)
from graph_platform.workspace import Query, Workspace
from graph_platform.cli import CommandError, Terminal, parse_command

__all__ = [
    "search",
    "filter_graph",
    "parse_filter",
    "FilterCondition",
    "FilterError",
    "PluginManager",
    "Platform",
    "PlatformError",
    "PluginNotFoundError",
    "GraphNotLoadedError",
    "WorkspaceNotFoundError",
    "Workspace",
    "Query",
    "Terminal",
    "CommandError",
    "parse_command",
]