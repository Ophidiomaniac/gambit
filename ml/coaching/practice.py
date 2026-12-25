import hashlib
import random

from sqlalchemy import select

from app.models import AccountGame, Activity, AnalyzedMove, Game, GameAnalysis
from ml.coaching import evidence
from ml.coaching.service import CoachError


def candidates(db, tag):
    seen = set()
    runs = db.scalars(select(GameAnalysis).where(GameAnalysis.status == "complete")
                      .order_by(GameAnalysis.game_id, GameAnalysis.version.desc()))
    for run in runs:
        if run.game_id in seen:
            continue
        seen.add(run.game_id)
        game = db.get(Game, run.game_id)
        colours = set(db.scalars(select(AccountGame.colour).where(AccountGame.game_id == run.game_id)))
        if not colours and game and game.owner_colour:
            colours.add(game.owner_colour)
        if len(colours) != 1:
            continue
        for move in db.scalars(select(AnalyzedMove).where(AnalyzedMove.analysis_id == run.id).order_by(AnalyzedMove.ply)):
            if move.colour not in colours:
                continue
            facts = evidence.position_evidence(move)
            if tag not in facts["tags"] or "move_accuracy" not in facts["tags"] or not facts["lines"]:
                continue
            best = facts["lines"][0]["uci"][0]
            if best == move.uci:
                continue
            options = {move.uci: move.san}
            for line in facts["lines"]:
                options[line["uci"][0]] = line["san"][0]
            if len(options) < 2:
                continue
            items = list(options.items())
            seed = hashlib.sha256(f"{run.id}:{move.ply}:{tag}".encode()).hexdigest()
            random.Random(seed).shuffle(items)
            yield {"analysis_id": run.id, "ply": move.ply, "fen": move.fen_before, "colour": move.colour,
                   "options": [{"uci": u, "san": s} for u, s in items]}, best, move


def exercises(db, tag):
    result = []
    for item, _, _ in candidates(db, tag):
        result.append(item)
        if len(result) == 30:
            break
    return result


def answer(db, tag, analysis_id, ply, choice, attempt):
    for item, best, move in candidates(db, tag):
        if item["analysis_id"] != analysis_id or item["ply"] != ply:
            continue
        if choice not in {o["uci"] for o in item["options"]}:
            raise CoachError(422, "Choose one of the offered moves")
        key = "coach-practice:" + attempt
        correct = choice == best
        if not db.scalar(select(Activity.id).where(Activity.event_key == key)):
            db.add(Activity(event_key=key, kind="coach_practice", count=1, details={
                "analysis_id": analysis_id, "ply": ply, "tag": tag, "correct": correct}))
            db.commit()
        return {"correct": correct, "best": next(o["san"] for o in item["options"] if o["uci"] == best),
                "line": evidence.variation(move.fen_before, move.lines[0]["uci"])["san"]}
    raise CoachError(404, "Practice position not found")
