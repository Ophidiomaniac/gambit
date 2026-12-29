"""Original curated studies of recurring chess structures and techniques."""
from dataclasses import dataclass
import re
import unicodedata

@dataclass(frozen=True)
class Pattern:
    id: str
    title: str
    phase: str
    level: int
    context: str
    setup: str
    white: str
    black: str
    caution: str


def slug(title):
    title = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", title).strip("-")


from ml.curriculum.content import CONTENT

PATTERNS = tuple(Pattern(**item) for item in CONTENT["patterns"]["catalogue"])
BY_ID = {p.id: p for p in PATTERNS}
assert len(BY_ID) == len(PATTERNS)

PINNED_IDS = set(CONTENT["patterns"]["pinned_ids"])
