"""Editorial beginner difficulty, based on prerequisites and calculation demands.

Levels are teaching estimates rather than playing ratings. Order within a level
is the recommended study order. Each entry includes the reason for its placement.
"""

from ml.curriculum.content import CONTENT

LABELS = {int(key): value for key, value in CONTENT["difficulty"]["labels"].items()}
RATINGS = CONTENT["difficulty"]["ratings"]

def difficulty(ident):
    return RATINGS[ident]

def easiest_first(items):
    return sorted(items, key=lambda item: (difficulty(item["id"])["level"],
                                           difficulty(item["id"])["order"]))
