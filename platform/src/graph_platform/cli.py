"""Commands for changing the graph of the active workspace from a terminal.

Every command is a :class:`Command` object (the Command design pattern):
:func:`parse_command` creates it from the text the user entered, and
:class:`Terminal` executes it and remembers the output. Nothing here depends
on Django, so the same terminal can be used from any other user interface.
"""

from __future__ import annotations
import re
import shlex
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from graph_api import AttributeValue, Edge, GraphError, Node, convert_value
from graph_platform.platform import Platform
from graph_platform.workspace import Workspace

# "Name=Alice", but not a comparison such as "Name==Alice" or "Age>=30".
_ATTRIBUTE_SEARCH = re.compile(r"([^=!<>]+)=([^=].*)")


class CommandError(ValueError):
    """Raised when a command is not valid or cannot be executed."""


class Command(ABC):
    """One command that can be executed on a workspace."""

    @abstractmethod
    def execute(self, workspace: Workspace) -> str:
        """Execute the command and return the message for the user.

        Raises GraphError or ValueError if the command cannot be executed.
        The workspace is then not changed.
        """


@dataclass(frozen=True)
class CreateNode(Command):
    node_id: str
    properties: dict[str, AttributeValue]

    def execute(self, workspace: Workspace) -> str:
        workspace.graph.add_node(Node(self.node_id, dict(self.properties)))
        return f"Node {self.node_id} is created."


@dataclass(frozen=True)
class EditNode(Command):
    node_id: str
    properties: dict[str, AttributeValue]

    def execute(self, workspace: Workspace) -> str:
        workspace.graph.update_node(self.node_id, self.properties)
        return f"Node {self.node_id} is changed."


@dataclass(frozen=True)
class DeleteNode(Command):
    node_id: str

    def execute(self, workspace: Workspace) -> str:
        workspace.graph.remove_node(self.node_id)
        return f"Node {self.node_id} is deleted."


@dataclass(frozen=True)
class CreateEdge(Command):
    edge_id: str
    source: str
    target: str
    properties: dict[str, AttributeValue]

    def execute(self, workspace: Workspace) -> str:
        workspace.graph.add_edge(
            Edge(self.edge_id, self.source, self.target, dict(self.properties))
        )
        return f"Edge {self.edge_id} from {self.source} to {self.target} is created."


@dataclass(frozen=True)
class EditEdge(Command):
    edge_id: str
    properties: dict[str, AttributeValue]

    def execute(self, workspace: Workspace) -> str:
        workspace.graph.update_edge(self.edge_id, self.properties)
        return f"Edge {self.edge_id} is changed."


@dataclass(frozen=True)
class DeleteEdge(Command):
    edge_id: str

    def execute(self, workspace: Workspace) -> str:
        workspace.graph.remove_edge(self.edge_id)
        return f"Edge {self.edge_id} is deleted."


@dataclass(frozen=True)
class FilterGraph(Command):
    """Applies conditions joined with ``&&``; a node must satisfy all of them."""

    text: str

    def execute(self, workspace: Workspace) -> str:
        applied = len(workspace.queries)
        try:
            for condition in self.text.split("&&"):
                workspace.filter(condition)
        except ValueError:
            while len(workspace.queries) > applied:
                workspace.remove_query(applied)
            raise
        return _matching(workspace)


@dataclass(frozen=True)
class SearchGraph(Command):
    """Searches all attributes, or only one of them if the text is ``Name=Alice``."""

    text: str

    def execute(self, workspace: Workspace) -> str:
        match = _ATTRIBUTE_SEARCH.fullmatch(self.text)
        if match:
            workspace.filter(f"{match[1]} == {match[2]}")
        else:
            workspace.search(self.text)
        return _matching(workspace)


@dataclass(frozen=True)
class Reset(Command):
    def execute(self, workspace: Workspace) -> str:
        workspace.reset()
        return "All searches and filters are removed."


@dataclass(frozen=True)
class Clear(Command):
    def execute(self, workspace: Workspace) -> str:
        workspace.reset()
        workspace.graph.clear()
        return "The whole graph is deleted."


HELP = """\
create node --id=ID [--property NAME=VALUE ...]
edit node --id=ID --property NAME=VALUE ...
delete node --id=ID
create edge --id=ID [--property NAME=VALUE ...] SOURCE_ID TARGET_ID
edit edge --id=ID --property NAME=VALUE ...
delete edge --id=ID
filter 'Age>30 && Height>=150'
search 'Alice'  or  search 'Name=Alice'
reset   remove all searches and filters
clear   delete the whole graph
help    show this list
Values with spaces are written in quotes: --property Name='Ana Ilic'"""


def parse_command(line: str) -> Command:
    """Create a command from the text the user entered.

    Text after ``#`` is a comment, if ``#`` is at the start of a word.

    Raises CommandError if the text is not a valid command.
    """
    try:
        words = shlex.split(line)
    except ValueError as error:
        raise CommandError(f"Invalid command: {error}") from None
    for position, word in enumerate(words):
        if word.startswith("#"):
            words = words[:position]
            break
    if not words:
        raise CommandError("The command is empty")

    name, rest = words[0], words[1:]
    if name in _TEXT_COMMANDS:
        if not rest:
            raise CommandError(f"Command '{name}' needs a text, see help")
        return _TEXT_COMMANDS[name](" ".join(rest))
    if name in _SIMPLE_COMMANDS:
        if rest:
            raise CommandError(f"Command '{name}' takes no arguments")
        return _SIMPLE_COMMANDS[name]()
    if name in ("create", "edit", "delete"):
        if not rest or rest[0] not in ("node", "edge"):
            raise CommandError(f"Write '{name} node' or '{name} edge'")
        return _change_command(name, rest[0], _parse_arguments(rest[1:]))
    raise CommandError(f"Unknown command '{name}', see help")


_TEXT_COMMANDS = {"filter": FilterGraph, "search": SearchGraph}
_SIMPLE_COMMANDS = {"reset": Reset, "clear": Clear}


@dataclass
class _Arguments:
    """The arguments of a create, edit or delete command."""

    id: str = ""
    properties: dict[str, AttributeValue] = field(default_factory=dict)
    others: list[str] = field(default_factory=list)


def _parse_arguments(words: list[str]) -> _Arguments:
    """Read --id and --property (as ``--id=1`` or ``--id 1``) and the other words."""
    arguments = _Arguments()
    remaining = iter(words)
    for word in remaining:
        if not word.startswith("--"):
            arguments.others.append(word)
            continue
        option, has_value, value = word.partition("=")
        if option not in ("--id", "--property"):
            raise CommandError(f"Unknown option '{option}'")
        if not has_value:
            value = next(remaining, "")
        if option == "--id":
            if arguments.id:
                raise CommandError("Option --id is given twice")
            arguments.id = value
        else:
            name, has_value, text = value.partition("=")
            if not name or not has_value:
                raise CommandError(f"Invalid property '{value}'; use --property NAME=VALUE")
            arguments.properties[name] = convert_value(text)
    if not arguments.id:
        raise CommandError("Option --id is missing")
    return arguments


def _change_command(action: str, kind: str, arguments: _Arguments) -> Command:
    """Return the create, edit or delete command for a node or an edge."""
    others = arguments.others
    if action == "create" and kind == "edge":
        if len(others) != 2:
            raise CommandError("Give the ids of exactly two nodes, e.g. create edge --id=e1 1 2")
        return CreateEdge(arguments.id, others[0], others[1], arguments.properties)
    if others:
        raise CommandError(f"Unexpected argument '{others[0]}'")
    if action == "create":
        return CreateNode(arguments.id, arguments.properties)
    if action == "edit":
        if not arguments.properties:
            raise CommandError("Give at least one --property NAME=VALUE")
        command = EditNode if kind == "node" else EditEdge
        return command(arguments.id, arguments.properties)
    if arguments.properties:
        raise CommandError("Option --property cannot be used with delete")
    return DeleteNode(arguments.id) if kind == "node" else DeleteEdge(arguments.id)


def _matching(workspace: Workspace) -> str:
    """Return how many nodes of the original graph are shown."""
    return f"Showing {len(workspace.view.nodes)} of {len(workspace.graph.nodes)} nodes."


@dataclass(frozen=True)
class TerminalEntry:
    """One entered line and its output."""

    line: str
    output: str
    failed: bool = False


class Terminal:
    """Executes commands on the active workspace of the platform."""

    def __init__(self, platform: Platform):
        self._platform = platform
        self._history: list[TerminalEntry] = []

    @property
    def history(self) -> list[TerminalEntry]:
        """All entered lines with their output, the oldest first (a copy of the list)."""
        return list(self._history)

    def run(self, line: str) -> TerminalEntry:
        """Execute one line and return it with its output.

        An error does not raise; it is returned as the output of a failed entry.
        """
        line = line.strip()
        try:
            entry = TerminalEntry(line, self._execute(line))
        except (GraphError, ValueError) as error:
            entry = TerminalEntry(line, str(error), failed=True)
        self._history.append(entry)
        return entry

    def _execute(self, line: str) -> str:
        if line == "help":
            return HELP
        command = parse_command(line)
        workspace = self._platform.active_workspace
        if workspace is None:
            raise CommandError("Load a graph first")
        return command.execute(workspace)
