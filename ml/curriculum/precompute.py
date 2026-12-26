"""Precompute local coach supplements inside the backend environment."""
import argparse

from sqlalchemy.orm import Session
from app.database import engine
from ml.curriculum import enrich
from ml.curriculum.study import chapters
from ml.openings.course import BY_ID as openings
from ml.endgames.course import BY_ID as endgames
from ml.learning.catalog import BY_ID as concepts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", choices=("all", "opening", "endgame", "concept"), default="all")
    parser.add_argument("--lesson", help="A single course ID")
    parser.add_argument("--limit", type=int, default=0, help="Maximum new courses, zero means all")
    args = parser.parse_args()
    catalogs = {"opening": openings, "endgame": endgames, "concept": concepts}
    targets = [(kind, lesson) for kind, catalog in catalogs.items()
               if args.kind in ("all", kind) for lesson in catalog
               if not args.lesson or args.lesson == lesson]
    if not targets or args.limit < 0:
        parser.error("No matching courses or invalid limit")
    bind = engine()
    processed = 0
    try:
        for kind, lesson in targets:
            chapters(kind, lesson)  # Validate the authored positions first.
            with Session(bind) as db:
                state, _ = enrich.status(db, kind, lesson)
            if state == "ready":
                continue
            enrich.generate(bind, kind, lesson, enrich.cache_key(kind, lesson))
            with Session(bind) as db:
                state, _ = enrich.status(db, kind, lesson)
            print(f"{kind}/{lesson}: {state}", flush=True)
            processed += 1
            if args.limit and processed >= args.limit:
                break
    finally:
        bind.dispose()


if __name__ == "__main__":
    main()
