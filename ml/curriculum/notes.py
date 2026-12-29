"""Compatibility views of the shared curriculum catalogue."""
from ml.curriculum.content import CONTENT, frozen

OPENINGS = frozen(CONTENT["study_notes"]["openings"])
ENDGAMES = frozen(CONTENT["study_notes"]["endgames"])
MIDDLEGAMES = frozen(CONTENT["study_notes"]["middlegames"])
CONCEPT_NOTES = frozen(CONTENT["study_notes"]["concepts"])
