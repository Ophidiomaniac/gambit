"""Generate coach steps from local Maia predictions on demand."""
import chess
from sqlalchemy import select

from app.study_models import CoachPosition, RatingEvent
from app.models import AnalyzedMove
from ml.coaching import ratings, study, llm, evidence
import json
from ml.coaching.exploration import move_description, plain_coach_text
from ml.coaching.service import CoachError
from ml.human import maia


def current_rating(db):
    latest = db.scalar(select(RatingEvent).where(RatingEvent.kind == "gambit")
                       .order_by(RatingEvent.created_at.desc(), RatingEvent.id.desc()).limit(1))
    return max(600, min(2600, latest.rating if latest else ratings.chess_rating(db) or 1200))


def continuation(fen, first, elo):
    board = chess.Board(fen)
    moves = []
    for uci in [first]:
        move = chess.Move.from_uci(uci)
        if move not in board.legal_moves:
            return moves
        moves.append(uci)
        board.push(move)
    while len(moves) < 4 and not board.is_game_over():
        options = maia.predict(board.fen(), elo, elo, count=1)["moves"]
        if not options:
            break
        uci = options[0]["uci"]
        board.push_uci(uci)
        moves.append(uci)
    return moves


def narrate(board, played, generated, branches):
    line_evidence = [{"step": i, "perspective": step["title"], "facts": step["body"],
                 "line": evidence.variation(
                     board.fen(), branch["moves"])["san"]}
                for i, (step, branch) in enumerate(zip(generated, branches))]
    messages = [{"role": "system", "content": "Explain each supplied chess line in one or two short sentences. "
                 "Use concrete ideas supported by the moves. These are Maia predictions, not actual grandmaster games "
                 "or forced moves. Do not mention centipawns or numerical evaluations. "
                 "Return only a JSON object mapping each step number to its explanation."},
                {"role": "user", "content": json.dumps({"played": played, "lines": line_evidence})}]
    try:
        text, _ = llm.complete(messages, max_tokens=4096, reasoning_budget=2048, timeout=180)
        data = json.loads(text[text.index("{"):text.rindex("}") + 1])
        for i, step in enumerate(generated):
            value = data.get(str(i))
            if isinstance(value, str) and 0 < len(value) <= 1000:
                step["body"] = plain_coach_text(value, step["body"])
    except (llm.CoachUnavailable, ValueError, TypeError):
        pass


def ensure(db, analysis_id, ply):
    position = db.get(CoachPosition, (analysis_id, ply))
    move = db.get(AnalyzedMove, (analysis_id, ply))
    if not position or not move:
        raise CoachError(404, "Coach position not found")
    elo = current_rating(db)
    existing = [s for s in position.steps if s.get("human_rating") == elo]
    if existing:
        return {"steps": position.steps, "branches": [study.line_data(db.get(study.StudyLine, s["line_id"])) for s in existing]}
    if not maia.status()["available"]:
        raise CoachError(503, "Maia is unavailable. Enable the optional Maia setup to use human lines.")
    board = chess.Board(move.fen_before)
    generated = []
    branches = []
    for rating, count, title in ((2600, 3, "This is what pros would do"), (elo, 1, "This sequence would also work for your ELO")):
        options = maia.predict(board.fen(), rating, rating, count=count)["moves"]
        for i, option in enumerate(options, 1):
            line = continuation(board.fen(), option["uci"], rating)
            if not line:
                continue
            name = f"{title} · Maia {rating}" + (f" · line {i}" if count > 1 else "")
            row = study.add_line(db, analysis_id, ply - 1, line, "coach_human", name)
            branches.append(study.line_data(row))
            body = move_description(board, chess.Move.from_uci(option["uci"]))
            if len(line) > 1:
                after = board.copy()
                after.push_uci(line[0])
                body += " Maia's likely reply is " + after.san(chess.Move.from_uci(line[1])) + "."
            generated.append({"title": name, "body": body, "line_id": row.id, "human_rating": elo})
    narrate(board, move.san, generated, branches)
    base = [s for s in position.steps if "human_rating" not in s]
    position.steps = base + generated
    db.commit()
    return {"steps": position.steps, "branches": branches}
