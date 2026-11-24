# hash xml bytes

import hashlib

from lxml import etree


def content_hash(tree: etree._ElementTree) -> str:
    normalized = etree.tostring(tree, method="c14n")
    hashed = hashlib.sha256(normalized).hexdigest()
    return hashed
