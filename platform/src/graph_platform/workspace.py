"""A workspace: one loaded graph together with its active searches and filters."""

from __future__ import annotations
from dataclasses import dataclass

from graph_api import Graph
from graph_platform.query import filter_graph, search

_OPERATIONS = {"search": search, "filter": filter_graph}


@dataclass(frozen=True)
class Query:
    """One active query, e.g. Query("filter", "Age > 30")."""

    kind: str
    text: str

    def apply(self, graph: Graph) -> Graph:
        """Return the subgraph of graph that matches the query."""
        return _OPERATIONS[self.kind](graph, self.text)


class Workspace:
    """Keeps the original graph and the queries that are applied to it.

    The original graph is never changed by a query. The shown graph is always
    computed from the original, so it also follows later changes of the original.
    """

    def __init__(self, workspace_id: int, name: str, graph: Graph):
        """Create a workspace without queries.

        :param workspace_id: The unique id of the workspace.
        :param name: The name shown to the user.
        :param graph: The original graph.
        """
        self.id = workspace_id
        self.name = name
        self.graph = graph
        self._queries: list[Query] = []

    @property
    def queries(self) -> list[Query]:
        """The active queries, in the order they are applied (a copy of the list)."""
        return list(self._queries)

    @property
    def view(self) -> Graph:
        """The graph to show: the original with all active queries applied in order."""
        graph = self.graph
        for query in self._queries:
            graph = query.apply(graph)
        return graph

    def search(self, text: str) -> None:
        """Add a search to the active queries.

        Raises ValueError if text is empty.
        """
        self._add(Query("search", text.strip()))

    def filter(self, text: str) -> None:
        """Add a filter to the active queries, e.g. "Age > 30".

        Raises ValueError if text is empty.
        Raises FilterError if the filter is not valid.
        """
        self._add(Query("filter", text.strip()))

    def remove_query(self, position: int) -> None:
        """Remove the query at the given position in queries, counted from 0.

        Raises ValueError if there is no query at that position.
        """
        if not 0 <= position < len(self._queries):
            raise ValueError(f"There is no query at position {position}")
        del self._queries[position]

    def reset(self) -> None:
        """Remove all queries, so that the original graph is shown again."""
        self._queries.clear()

    def _add(self, query: Query) -> None:
        """Add a query, but only if it can be applied to the shown graph."""
        if not query.text:
            raise ValueError(f"The {query.kind} is empty")
        query.apply(self.view)
        self._queries.append(query)