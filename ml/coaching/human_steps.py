"""Generate coach steps from local Maia predictions on demand."""
import chess
from sqlalchemy import select

from app.study_models import CoachPosition, RatingEvent
from app.models import AnalyzedMove
from ml.coaching import ratings, study, llm, evidence, coach_chain, board_tactics, prompts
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
                     board.fen(), branch["moves"])["san"],
                 "events": board_tactics.line_events(board.fen(), branch["moves"])}
                for i, (step, branch) in enumerate(zip(generated, branches))]
    try:
        text, _ = coach_chain.generate("human", {"position": prompts.board_snapshot(board.fen()),
                                         "played": played, "lines": line_evidence})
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
            generated.append({"title": name, "body": body, "line_id": row.id, "human_rating": elo, "human_pending": True})
    base = [s for s in position.steps if "human_rating" not in s]
    position.steps = base + generated
    db.commit()
    return {"steps": position.steps, "branches": branches}

def stream_step(db, analysis_id, ply, index):
    position = db.get(CoachPosition, (analysis_id, ply))
    move = db.get(AnalyzedMove, (analysis_id, ply))
    if not position or not move or not 0 <= index < len(position.steps):
        raise CoachError(404, "Coach step not found")
    step = position.steps[index]
    if "human_rating" not in step:
        raise CoachError(422, "Not a human line")
    row = db.get(study.StudyLine, step["line_id"])
    if not row:
        raise CoachError(404, "Coach line not found")
    if not step.get("human_pending"):
        return iter([step["body"]])
    line = row.moves
    data = {"board": move.fen_before, "selected move": move.san, "perspective": step["title"],
            "predicted line": evidence.variation(move.fen_before, line)["san"],
            "events": board_tactics.line_events(move.fen_before, line)}
    bind = db.get_bind()
    def generate():
        chunks = []
        for chunk in coach_chain.stream("human_live", data):
            if chunk is llm.STREAM_RESET:
                chunks = []
            else:
                chunks.append(chunk)
            yield chunk
        body = plain_coach_text("".join(chunks), "")
        if body:
            from sqlalchemy.orm import Session
            with Session(bind) as writer:
                saved = writer.get(CoachPosition, (analysis_id, ply))
                if saved and index < len(saved.steps) and saved.steps[index].get("line_id") == step["line_id"]:
                    updated = [dict(s) for s in saved.steps]
                    updated[index].update(body=body, human_pending=False)
                    saved.steps = updated
                    writer.commit()
    return generate()
