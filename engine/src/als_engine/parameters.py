"""Read setting form Live Set into Parameter objects."""

from dataclasses import dataclass

from lxml import etree

from .tracks import SUPPORTED_TRACKS


@dataclass(frozen=True)
class Parameter:
    pointee_id: int
    tag: str
    value: str
    track_id: int | None  # None for parameters on the Main track, which has no ID


def read_parameters(tree: etree._ElementTree) -> dict[int, Parameter]:
    """Read every setting element (Manual + AutomationTarget children) keyed by pointee ID.

    Args:
        tree: parsed set

    Returns:
        dict mapping pointee ID to Parameter

    Raises:
        ValueError: a parameter or its track is missing an Id or Value
    """
    root = tree.getroot()
    parameters = {}

    for element in root.iter("Manual"):
        parent_element = element.getparent()
        if parent_element is None:
            raise ValueError(f"invalid set file: missing parent element for {element.tag}")
        tag = str(parent_element.tag)
        automation_target = parent_element.find("AutomationTarget")
        if automation_target is None:
            continue
        pointee_id = automation_target.get("Id")
        if not pointee_id:
            raise ValueError(f"invalid set file: missing Pointee Id attribute for {tag}")
        pointee_id = int(pointee_id)
        value = element.get("Value")
        if value is None:
            raise ValueError(f"invalid set file: missing 'Value' attribute for {tag}")

        track_id = None
        for ancestor in element.iterancestors():
            if str(ancestor.tag) in SUPPORTED_TRACKS:
                track_id = ancestor.get("Id")
                if not track_id:
                    raise ValueError(f"invalid set file: missing track Id for {ancestor.tag}")
                track_id = int(track_id)
                break

        parameters[pointee_id] = Parameter(
            pointee_id=pointee_id, tag=tag, value=value, track_id=track_id
        )

    return parameters
