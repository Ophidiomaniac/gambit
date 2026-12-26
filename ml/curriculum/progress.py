"""Upgrade five-stage course progress without losing completed work."""
VERSION = 2
LEGACY = {0: 0, 1: 5, 2: 6, 3: 7, 4: 8}


def upgrade(details, endgame=False):
    if details.get("curriculum_version") == VERSION:
        return {"curriculum_version": VERSION, "stage": details.get("stage", 0),
                "stages": dict(details.get("stages", {}))}
    old = details.get("stages", {})
    stages = {str(LEGACY[int(k)]): dict(v) for k, v in old.items() if int(k) in LEGACY}
    if endgame:
        # Old endgame stages used different starting positions. Keep any
        # in-progress path attached to its original position until restarted.
        for previous in (2, 3, 4):
            state = stages.get(str(LEGACY[previous]))
            if state and (state.get("path") or state.get("unit", 0)):
                state["legacy_position"] = previous
    if old.get("0", {}).get("done"):
        for i in range(1, 5):
            stages[str(i)] = {"done": True}
    return {"curriculum_version": VERSION, "stage": LEGACY.get(details.get("stage", 0), 0),
            "stages": stages}
