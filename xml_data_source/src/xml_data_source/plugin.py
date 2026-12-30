"""XML data source plugin."""

from __future__ import annotations
import xml.etree.ElementTree as ET

from graph_api import DataSourcePlugin, Graph
from xml_data_source.builder import XmlGraphBuilder


class XmlDataSource(DataSourcePlugin):
    """Builds a graph from any XML file.

    The rules for turning elements into nodes and edges are described
    in :class:`XmlGraphBuilder`.
    """

    def identifier(self) -> str:
        return "xml"

    def name(self) -> str:
        return "XML file"

    def parameters(self) -> list[str]:
        return ["file_path"]

    def load(self, **params: str) -> Graph:
        """Read the XML file at ``file_path`` and return its graph.

        Raises ValueError if the file cannot be read or is not valid XML.
        """
        file_path = params["file_path"]
        try:
            root = ET.parse(file_path).getroot()
        except OSError as error:
            raise ValueError(f"Cannot read file '{file_path}': {error.strerror}") from error
        except (ET.ParseError, LookupError, ValueError) as error:
            raise ValueError(f"File '{file_path}' is not valid XML: {error}") from error
        return XmlGraphBuilder(root).build()
