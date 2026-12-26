"""Replace legacy puzzle tags with one primary theme. Preview unless --apply is given."""
import argparse
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import engine
from app.models import Activity
from app.puzzle_models import Puzzle
from ml.puzzles.themes import primary_theme


def retag(db, apply=False):
    counts = Counter()
    changed = 0
    for puzzle in db.scalars(select(Puzzle)):
        theme = primary_theme(puzzle.fen, puzzle.solution, puzzle.themes)
        counts[theme] += 1
        if puzzle.themes != [theme]:
            changed += 1
            if apply:
                puzzle.themes = [theme]
    if apply:
        for event in db.scalars(select(Activity).where(Activity.kind.in_(
                ("general_puzzle_solved", "general_puzzle_failed")))):
            details = dict(event.details or {})
            puzzle = db.get(Puzzle, details.get("puzzle_id")) if details.get("puzzle_id") else None
            details.pop("themes", None)
            if puzzle:
                details["theme"] = puzzle.themes[0]
            event.details = details
    if apply:
        db.commit()
    return changed, counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    with Session(engine()) as db:
        changed, counts = retag(db, args.apply)
    print(("Updated" if args.apply else "Would update"), changed, "puzzles")
    print(dict(counts.most_common()))
