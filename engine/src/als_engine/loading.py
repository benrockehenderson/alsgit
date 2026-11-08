"""Read Ableton Live Set (.als) files into lxml trees."""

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
