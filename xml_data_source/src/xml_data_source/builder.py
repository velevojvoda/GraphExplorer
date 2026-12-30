"""Turns a parsed XML document into a graph."""

from __future__ import annotations
import re
from datetime import date
from typing import Iterable, Iterator
from xml.etree.ElementTree import Element

from graph_api import AttributeValue, Edge, Graph, Node

REFERENCE = "reference"

# Numbers with leading zeros or a plus sign (e.g. phone numbers) stay text.
_INT = re.compile(r"-?(0|[1-9][0-9]*)")
_FLOAT = re.compile(r"-?(0|[1-9][0-9]*)\.[0-9]+")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")

# One step of a path: a tag with an optional position, e.g. "Person[2]".
_STEP = re.compile(r"([^\[\]]+)(?:\[([1-9][0-9]*)\])?")


class XmlGraphBuilder:
    """Builds a directed graph from the root element of an XML document.

    - An element with children becomes a node, and an edge connects it to its parent.
    - An element without children is only an attribute of its parent:
      ``<name>Alice</name>`` gives ``name``. Its XML attributes are added too:
      ``<price currency="EUR">25</price>`` gives ``price`` and ``price_currency``.
    - The XML attribute ``reference="..."`` becomes an edge to another node, which
      makes cycles possible. Its value is the ``id`` of that element or a path to
      it, e.g. ``../../Person[2]``. If there is no such node, ``reference`` is
      an ordinary attribute.
    - Other XML attributes have only a value and no node to lead to, so they
      become attributes of the node.
    """

    def __init__(self, root: Element):
        self._root = root
        self._parents = {child: parent for parent in root.iter() for child in parent}
        self._by_id: dict[str, Element] = {}
        for element in root.iter():
            if element.get("id") and self._is_node(element):
                self._by_id.setdefault(element.get("id"), element)
        self._targets = self._find_reference_targets()

    def build(self) -> Graph:
        """Return the graph of the document."""
        graph = Graph(directed=True)
        elements = [element for element in self._root.iter() if self._is_node(element)]
        node_ids = self._choose_node_ids(elements)
        for element in elements:
            graph.add_node(Node(node_ids[element], self._node_attributes(element)))
        for number, (source, target, attributes) in enumerate(self._connections(), start=1):
            graph.add_edge(Edge(f"e{number}", node_ids[source], node_ids[target], attributes))
        return graph

    def _connections(self) -> Iterator[tuple[Element, Element, dict[str, AttributeValue]]]:
        """Yield the source, the target and the attributes of every edge."""
        for element in self._root.iter():
            parent = self._parents.get(element)
            target = self._targets.get(element)
            if self._is_link(element):
                yield parent, target, self._own_attributes(element, "name")
                continue
            if parent is not None and self._is_node(element):
                yield parent, element, {"name": _local_name(element.tag)}
            if target is not None:
                yield element, target, {"name": REFERENCE}

    def _is_link(self, element: Element) -> bool:
        """Return True if the element only points to another element.

        It is then drawn as an edge from its parent, not as a node.
        """
        return element in self._targets and not self._is_node(element)

    def _is_node(self, element: Element) -> bool:
        """Return True if the element has children. The root is always a node."""
        return element is self._root or len(element) > 0

    def _node_attributes(self, element: Element) -> dict[str, AttributeValue]:
        """Return the element's own attributes and its children that are only attributes."""
        attributes = self._own_attributes(element, "tag")
        for child in element:
            if not self._is_node(child) and not self._is_link(child):
                name, text = _local_name(child.tag), (child.text or "").strip()
                if text or not child.attrib:
                    _add(attributes, name, text)
                for key, value in child.attrib.items():
                    _add(attributes, f"{name}_{_local_name(key)}", value)
        return attributes

    def _own_attributes(self, element: Element, tag_name: str) -> dict[str, AttributeValue]:
        """Return the tag (named tag_name), the XML attributes and the text of the element."""
        attributes: dict[str, AttributeValue] = {tag_name: _local_name(element.tag)}
        for name, value in element.attrib.items():
            if name != REFERENCE or element not in self._targets:
                _add(attributes, _local_name(name), value)
        parts = [element.text] + [child.tail for child in element]
        text = " ".join(part.strip() for part in parts if part and part.strip())
        if text:
            _add(attributes, "text", text)
        return attributes

    def _choose_node_ids(self, elements: list[Element]) -> dict[Element, str]:
        """Return a unique node id for every element.

        It is the ``id`` attribute if the element has one that is not used yet,
        otherwise the tag with a number, e.g. ``Person_2``.
        """
        node_ids = {}
        counts: dict[str, int] = {}
        for element in elements:
            node_id = element.get("id")
            if self._by_id.get(node_id) is not element:
                tag = _local_name(element.tag)
                while True:
                    counts[tag] = counts.get(tag, 0) + 1
                    node_id = f"{tag}_{counts[tag]}"
                    if node_id not in self._by_id:
                        break
            node_ids[element] = node_id
        return node_ids

    def _find_reference_targets(self) -> dict[Element, Element]:
        """Return the target of every element with a reference that can be resolved."""
        targets = {}
        for element in self._root.iter():
            reference = element.get(REFERENCE, "").strip()
            if reference:
                target = self._by_id.get(reference)
                if target is None:
                    target = self._follow_path(element, reference)
                if target is not None and self._is_node(target):
                    targets[element] = target
        return targets

    def _follow_path(self, start: Element, path: str) -> Element | None:
        """Return the element at an XPath-like path, or None if there is none.

        Supports ``..``, ``.``, ``Tag`` and ``Tag[position]``, counted from 1.
        A path that starts with ``/`` is followed from the root, others from start.
        """
        steps = path.split("/")
        current: Element | None = start
        if path.startswith("/"):
            steps = steps[1:]
            if _child_at([self._root], steps[0]) is None:
                return None
            current, steps = self._root, steps[1:]
        for step in steps:
            if current is None:
                return None
            if step == "..":
                current = self._parents.get(current)
            elif step != ".":
                current = _child_at(current, step)
        return current


def _child_at(children: Iterable[Element], step: str) -> Element | None:
    """Return the child described by step, e.g. ``Person[2]``, or None."""
    match = _STEP.fullmatch(step)
    if match is None:
        return None
    tag, position = match[1], int(match[2] or 1)
    matching = [child for child in children if _local_name(child.tag) == tag]
    return matching[position - 1] if position <= len(matching) else None


def _local_name(name: str) -> str:
    """Return the name without its namespace: ``{http://a.b}Person`` is ``Person``."""
    return name.rpartition("}")[2]


def _add(attributes: dict[str, AttributeValue], name: str, text: str) -> None:
    """Add a value converted to its type. A repeated name gets a number: phone, phone_2."""
    key, number = name, 1
    while key in attributes:
        number += 1
        key = f"{name}_{number}"
    attributes[key] = convert_value(text)


def convert_value(text: str) -> AttributeValue:
    """Return text as int, float or date if it is written as one, otherwise as str."""
    text = text.strip()
    if _INT.fullmatch(text):
        return int(text)
    if _FLOAT.fullmatch(text):
        return float(text)
    if _DATE.fullmatch(text):
        try:
            return date.fromisoformat(text)
        except ValueError:  # looks like a date but does not exist, e.g. 2026-02-31
            return text
    return text
