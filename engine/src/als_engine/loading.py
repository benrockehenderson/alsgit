"""Read Ableton Live Set (.als) files into lxml trees, and write trees back to .als files."""

import gzip
from pathlib import Path

from lxml import etree


def load_als(path: str | Path) -> etree._ElementTree:
    """Load an Ableton Live set's parsed tree.

    Args:
        path: .als file, compressed xml

    Returns:
        ElementTree object that wraps document root

    Raises:
        gzip.BadGzipFile: file isn't gzip
        lxml.etree.XMLSyntaxError: gzip file isn't XML
        FileNotFoundError: path DNE
    """
    parser = etree.XMLParser(resolve_entities=False)

    with gzip.open(path) as file:
        tree = etree.parse(file, parser=parser)
    return tree


def save_als(tree: etree._ElementTree, path: str | Path) -> None:
    """Save a parsed tree as (.als) file.

    Args:
        tree: ElementTree to save
        path: where to write the .als file

    Raises:
        FileExistsError: a file already exists at path (never overwrite)
    """
    xml_bytes = etree.tostring(tree, encoding="UTF-8", xml_declaration=True)

    with gzip.open(path, "xb") as file:
        file.write(xml_bytes)
