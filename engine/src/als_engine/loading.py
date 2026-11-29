"""Read Ableton Live Set (.als) files into lxml trees, and write trees back to .als files."""

import gzip
import io
import zlib
from pathlib import Path
from typing import BinaryIO

from lxml import etree


class SetTooLargeError(ValueError):
    pass


class InvalidSetError(ValueError):
    pass


def load_als(
    source: str | Path | BinaryIO, *, max_xml_bytes: int | None = None
) -> etree._ElementTree:
    """Load an Ableton Live set's parsed tree.

    Args:
        source: path to .als file or file object
        max_xml_bytes: decompressed limit on the upload file

    Returns:
        ElementTree object that wraps document root

    Raises:
        SetTooLargeError: decompressed XML is over max_xml_bytes
        InvalidSetError: not gzip, truncated or corrupt gzip, not XML, or root isn't Ableton
        FileNotFoundError: source path doesn't exist
    """
    parser = etree.XMLParser(resolve_entities=False)
    read_size = -1 if max_xml_bytes is None else max_xml_bytes + 1

    try:
        with gzip.open(source) as file:
            xml_bytes = file.read(read_size)
    except (gzip.BadGzipFile, EOFError, zlib.error) as error:
        raise InvalidSetError("Not a valid gzip file") from error

    if max_xml_bytes is not None and len(xml_bytes) > max_xml_bytes:
        raise SetTooLargeError(f"Set is over {max_xml_bytes} bytes when decompressed")

    try:
        tree = etree.parse(io.BytesIO(xml_bytes), parser=parser)
    except etree.XMLSyntaxError as error:
        raise InvalidSetError("Not valid XML") from error

    if tree.getroot().tag != "Ableton":
        raise InvalidSetError("Root element is not Ableton")

    return tree


def save_als(tree: etree._ElementTree, path: str | Path) -> None:
    """Save a parsed tree as (.als) file.

    Args:
        tree: ElementTree to save
        path: where to write the .als file

    Raises:
        FileExistsError: a file already exists at path (never overwrite)
    """
    data = dump_als(tree)

    with open(path, "xb") as file:
        file.write(data)


def dump_als(tree: etree._ElementTree) -> bytes:
    # turn tree into bytes
    xml_bytes = etree.tostring(tree, encoding="UTF-8", xml_declaration=True)
    return gzip.compress(xml_bytes)
