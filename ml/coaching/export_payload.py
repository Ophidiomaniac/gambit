"""Print the current inference payload for a saved review move without calling the LLM."""
import argparse
import json

from sqlalchemy.orm import Session

from app.database import engine
from app.models import AnalyzedMove, Game, GameAnalysis
from ml.coaching import coach_chain, evidence, prompts
from ml.coaching.learner import owner_colour


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analysis-id", type=int, required=True)
    parser.add_argument("--ply", type=int, required=True)
    args = parser.parse_args()
    with Session(engine()) as db:
        run = db.get(GameAnalysis, args.analysis_id)
        move = db.get(AnalyzedMove, (args.analysis_id, args.ply))
        if not run or not move:
            parser.error("Review or ply not found")
        game = db.get(Game, run.game_id)
        facts = evidence.position_evidence(move, rich=True)
        facts["learner_colour"] = owner_colour(db, game) if game else None
        print(json.dumps(coach_chain.inference_payload("review", prompts.review_data(facts)),
                         indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
