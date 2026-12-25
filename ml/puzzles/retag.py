"""Refresh locally generated puzzle theme metadata without changing ratings."""
from sqlalchemy.orm import Session
from app.database import engine
from app.puzzle_models import Puzzle
from ml.puzzles.themes import puzzle_themes

if __name__ == "__main__":
    with Session(engine()) as db:
        rows = db.query(Puzzle).all()
        for puzzle in rows:
            puzzle.themes = puzzle_themes(puzzle.fen, puzzle.solution, puzzle.themes)
        db.commit()
        print(f"Updated {len(rows)} puzzle theme records")
