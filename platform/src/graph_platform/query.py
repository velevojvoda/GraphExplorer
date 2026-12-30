"""Search and filter operations over a graph.

Every operation returns a new subgraph and never changes the given graph,
so operations can be chained: ``search(filter_graph(g, "Age > 20"), "ali")``.
"""

from __future__ import annotations
import operator
from datetime import date

from graph_api import AttributeValue, Graph, Node
from graph_platform.filter_parser import FilterError, parse_filter

_COMPARATORS = {
    "==": operator.eq,
    "!=": operator.ne,
    ">": operator.gt,
    ">=": operator.ge,
    "<": operator.lt,
    "<=": operator.le,
}

def search(graph: Graph, query: str):
    """Return a subgraph with the nodes that match a free-text query.

    A node matches if the query is contained in the name or in the value of
    any of its attributes. The comparison ignores letter case, and values that
    are not strings (int, float, date) are compared by their text form.

    Only edges between the matching nodes are kept. An empty query (or one
    with only spaces) keeps all nodes.

    :param graph: The graph to search. It is not changed.
    :param query: The text to look for.
    :return: A new graph with the matching nodes and the edges between them. """

    text = query.strip().lower()
    if not text:
        return graph.subgraph(node.id for node in graph.nodes)
    return graph.subgraph(
        node.id for node in graph.nodes if _node_contains(node, text)
    )

def _node_contains(node: Node, text: str):
    """Return True if text is in any attribute name or value of the node.

    Text must already be in lower case. """
    return any(
        text in name.lower() or text in str(value).lower()
        for name, value in node.attributes.items()
    )

def filter_graph(graph: Graph, query: str):
    """Return a subgraph with the nodes whose attribute satisfies a filter query.

    The query has the form ``<attribute> <comparator> <value>``, e.g. ``"Age >= 30"``,
    where comparator is one of ``==``, ``!=``, ``>``, ``>=``, ``<``, ``<=``.

    The value is converted to the type of the node's attribute (int, float,
    date or str) and compared by that type, so ``"Age > 9"`` compares numbers,
    not text. If the attribute is int in some nodes and float in others, all of
    them are compared as float. A date is written as ``YYYY-MM-DD``. Nodes without
    the attribute are left out. Only edges between the kept nodes are kept.

    :param graph: The graph to filter. It is not changed.
    :param query: The filter query.
    :return: A new graph with the matching nodes and the edges between them.

    Raises FilterError if the query is not valid, or if the value cannot be
    converted to the type of the attribute. """
    condition = parse_filter(query)
    compare = _COMPARATORS[condition.comparator]
    has_float = any(
        isinstance(node.attributes.get(condition.attribute), float) for node in graph.nodes
    )
    selected = []
    for node in graph.nodes:
        if condition.attribute not in node.attributes:
            continue
        actual = node.attributes[condition.attribute]
        like = 0.0 if has_float and isinstance(actual, int) else actual
        expected = _convert(condition.value, like, condition.attribute)
        if compare(actual, expected):
            selected.append(node.id)
    return graph.subgraph(selected)

def _convert(text: str, like: AttributeValue, attribute: str):
    """Convert text to the type of like.

    Raises FilterError if text cannot be converted. """
    if isinstance(like, str):
        return text
    if isinstance(like, date):
        converter, type_name = date.fromisoformat, "date (YYYY-MM-DD)"
    elif isinstance(like, int):
        converter, type_name = int, "int"
    else:
        converter, type_name = float, "float"
    try:
        return converter(text)
    except ValueError:
        raise FilterError(
            f"Attribute '{attribute}' is {type_name}, but '{text}' is not"
        ) from None