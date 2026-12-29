"""Compatibility views of the shared endgame catalogue."""
from ml.curriculum.content import CONTENT, frozen

_data = CONTENT["endgames"]
_courses = {c[0]: c for c in _data["courses"]}
COURSES = tuple(frozen(_courses[i]) for i in _data["extra_ids"])
BLACK_STUDIES = set(_data["black_studies"])
