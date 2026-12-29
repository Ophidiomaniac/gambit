"""On-demand review chat. Only the requested move gets detailed evidence."""
import re
import chess
from sqlalchemy import select
from app.models import AnalyzedMove, GameAnalysis
from app.review_state import engine_ready
from ml.coaching import board_insights, coach_chain, evidence, prompts
from ml.coaching.service import CoachError


def review_moves(db, run_id):
    run = db.get(GameAnalysis, run_id)
    if not engine_ready(run):
        raise CoachError(404, "Completed engine analysis not found")
    return list(db.scalars(select(AnalyzedMove).where(AnalyzedMove.analysis_id == run_id)
                           .order_by(AnalyzedMove.ply)))


def resolve(moves, selected, question):
    by_ply = {m.ply: m for m in moves}
    # Accept explicit notation such as 12...Nf6, 12.Nf3 or "move 12 black".
    notation = re.search(r"\b(\d{1,3})\s*(\.\.\.|\.)(?=\s*[A-Za-z])", question)
    number = re.search(r"\b(?:move|turn|ply)\s*(\d{1,3})\b", question, re.I)
    if notation:
        n, colour = int(notation[1]), "black" if notation[2] == "..." else "white"
    elif re.search(r"\bply\s*\d{1,3}\b", question, re.I):
        ply = int(re.search(r"\bply\s*(\d{1,3})\b", question, re.I)[1])
        if ply not in by_ply:
            raise CoachError(422, "That ply is not in this game")
        return ply
    elif number:
        n = int(number[1])
        named = [m for m in moves if m.move_number == n and
                 re.search(r"(?<![A-Za-z0-9])" + re.escape(m.san) + r"(?![A-Za-z0-9])", question)]
        if len(named) == 1:
            return named[0].ply
        colour = "black" if re.search(r"\bblack\b", question, re.I) else (
            "white" if re.search(r"\bwhite\b", question, re.I) else
            (by_ply[selected].colour if selected in by_ply and by_ply[selected].move_number == n else "white"))
    else:
        if selected not in by_ply:
            raise CoachError(422, "Select a game move or specify a move number")
        return selected
    matches = [m.ply for m in moves if m.move_number == n and m.colour == colour]
    if not matches:
        raise CoachError(422, "That move is not in this game")
    return matches[0]


def focus_data(moves, ply, question, history):
    move = next((m for m in moves if m.ply == ply), None)
    if not move:
        raise CoachError(404, "Move not found")
    facts = evidence.position_evidence(move, rich=True)
    insights = board_insights.review_insights(move)
    # Include only the requested position's verified observations. The score
    # sheet supplies context for references without expanding other positions.
    def compact_options(options):
        return [{"moves": o["moves"], "observations": [
            {"text": i["text"], "position": i["fen"]} for i in o["insights"][:12]]}
            for o in options]
    data = {"position": prompts.review_data(facts), "question": question,
            "focus": {"ply": ply, "move_number": move.move_number, "colour": move.colour,
                      "played": move.san},
            "game_score": [{"number": m.move_number, "colour": m.colour, "move": m.san} for m in moves],
            "verified_lines": {"played": compact_options(insights["played"]),
                               "alternatives": compact_options(insights["alternatives"])},
            "history": history[-12:]}
    return data, insights


def stream(data):
    yield from coach_chain.stream("question", data)
