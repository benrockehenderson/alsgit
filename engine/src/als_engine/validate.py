from lxml import etree


def validate(tree: etree._ElementTree):
    list_ids = set()
    pointee_ids = set()
    highest_pointee_id = -1
    root = tree.getroot()

    # Rule 1: track list IDs are unique
    tracks_element = root.find("LiveSet/Tracks")
    if tracks_element is None:
        raise ValueError("invalid set: missing LiveSet/Tracks")
    for track in tracks_element:
        track_id = track.get("Id")
        if not track_id:
            raise ValueError(f"invalid set: {track.tag} has no Id")
        track_id = int(track_id)
        if track_id in list_ids:
            raise ValueError(f"invalid set: duplicate track list Id {track_id}")
        list_ids.add(track_id)

    # Rule 2: pointee IDs are unique across the whole set (Main track included)
    for element in root.iter():
        if not isinstance(element.tag, str):  # skip comments
            continue
        if "Target" in element.tag or element.tag == "Pointee":
            pid = element.get("Id")
            if pid is None:  # routing <Target Value="..."> is not a pointee
                continue
            pid = int(pid)
            if pid in pointee_ids:
                raise ValueError(f"invalid set: duplicate pointee Id {pid}")
            pointee_ids.add(pid)
            if pid > highest_pointee_id:
                highest_pointee_id = pid

    # Rule 3: NextPointeeId must be greater than every pointee ID
    next_pid_element = root.find("LiveSet/NextPointeeId")
    if next_pid_element is None:
        raise ValueError("invalid set: missing NextPointeeId")
    next_pid_value = next_pid_element.get("Value")
    if next_pid_value is None:
        raise ValueError("invalid set: NextPointeeId has no Value")
    next_pid = int(next_pid_value)
    if next_pid <= highest_pointee_id:
        raise ValueError(
            f"invalid set: NextPointeeId {next_pid} must be greater than {highest_pointee_id}"
        )

    # Rule 4: every PointeeId reference resolves (after all owners are collected)
    for element in root.iter("PointeeId"):
        pid = element.get("Value")
        if pid is None:
            raise ValueError("invalid set: PointeeId has no Value")
        pid = int(pid)
        if pid not in pointee_ids:
            raise ValueError(f"invalid set: PointeeId {pid} points at no target")
