"""Precompute pattern options into the configured database."""
import argparse
import os
import chess.engine
from app.database import engine as database
from sqlalchemy.orm import Session
from ml.patterns.catalog import PATTERNS
from ml.patterns.engine import calculate, save, stored


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pattern")
    args = parser.parse_args()
    bind = database()
    with chess.engine.SimpleEngine.popen_uci(os.environ.get("STOCKFISH_PATH", "/usr/games/stockfish")) as sf:
        sf.configure({"Threads": 1, "Hash": 64})
        for p in PATTERNS:
            if args.pattern and p.id != args.pattern:
                continue
            with Session(bind) as db:
                if stored(db, p):
                    continue
            save(bind, p, calculate(p, sf))
            print("Prepared", p.id, flush=True)


if __name__ == "__main__":
    main()
