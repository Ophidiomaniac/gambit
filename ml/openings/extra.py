"""Compatibility views of the shared opening catalogue."""
from ml.curriculum.content import CONTENT, frozen

_data = CONTENT["openings"]
_courses = {c["id"]: c for c in _data["courses"]}
COURSES = tuple((c["id"], c["title"], c["colour"], c["idea"], c["lines"][0])
                for c in (_courses[i] for i in _data["extra_ids"]))
DETAILS = {i: frozen(_data["details"][i]) for i in _data["extra_detail_ids"]}
BRANCHES = frozen(_data["branches"])
TACTICAL_BRANCHES = frozen(_data["tactical_branches"])
LINE_NOTES = frozen(_data["line_notes"])
GAMBIT_PARENTS = _data["gambit_parents"]
