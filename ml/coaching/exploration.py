"""On-demand coaching for a single explored move."""
from functools import lru_cache
import json
import re
import threading

import chess

from app.chess_api import AnalysisRequest, analyse
from ml.coaching import llm
from ml.coaching.move_facts import describe_move
from ml.coaching.service import CoachError

_coach_slot = threading.BoundedSemaphore(1)


def plain_coach_text(text, fallback):
    """Keep engine metrics out of learner-facing explanations, including older lessons."""
    sentences = re.split(r"(?<=[.!?])\s+", text)
    clean = [s for s in sentences if not re.search(r"\b(?:centipawns?|cp)\b|(?<!\w)[+−-]\d+(?:\.\d+)?", s, re.I)]
    return " ".join(clean).strip() or fallback


def move_description(board, move):
    facts = describe_move(board, move)
    text = f"{facts['san']} moves the {facts['piece']} from {facts['from']} to {facts['to']}."
    if facts.get("checkmate"):
        return text + " It delivers checkmate."
    if facts.get("gives_check"):
        text += " It gives check."
    if facts.get("captures"):
        text += f" It captures a {facts['captures']}."
    if facts.get("castling"):
        text += " Castling brings the rook toward the centre and moves the king."
    after = board.copy(stack=False)
    after.push(move)
    central = [sq for sq in (chess.D4, chess.E4, chess.D5, chess.E5)
               if after.is_attacked_by(board.turn, sq) and not board.is_attacked_by(board.turn, sq)]
    if central:
        text += " It adds control of " + ", ".join(chess.square_name(sq) for sq in central) + "."
    if facts["piece"] in ("knight", "bishop") and chess.square_rank(move.from_square) == (0 if board.turn else 7):
        text += " It develops a minor piece from the back rank."
    targets = facts.get("attacks_enemy_pieces_after", [])
    if targets:
        text += " It attacks " + ", ".join(t["piece"] + " on " + t["square"] for t in targets) + "."
    return text


def clean_lines(result):
    return [{"san": line["san"][:8], "uci": line["uci"][:8]} for line in result["lines"] if line["uci"]]


@lru_cache(maxsize=256)
def context(fen, uci):
    try:
        board = chess.Board(fen)
        move = chess.Move.from_uci(uci)
    except ValueError as exc:
        raise CoachError(422, "Invalid move or position") from exc
    if not board.is_valid() or move not in board.legal_moves:
        raise CoachError(422, "The move must be legal")
    before_lines = clean_lines(analyse(AnalysisRequest(fen=fen, seconds=.3)))
    description = move_description(board, move)
    played_san = board.san(move)
    board.push(move)
    after_lines = [] if board.is_game_over() else clean_lines(analyse(AnalysisRequest(fen=board.fen(), seconds=.3)))
    return {"fen": board.fen(), "fen_before": fen, "san": played_san, "description": description,
            "before_lines": before_lines, "lines": after_lines}


def comment_inputs(data):
    fallback = data["description"]
    facts = {"position_before": data["fen_before"], "played": data["san"], "played_facts": data["description"],
             "engine_alternatives": [line["san"][:4] for line in data["before_lines"]],
             "replies": [line["san"][:4] for line in data["lines"]]}
    if data["before_lines"]:
        best = data["before_lines"][0]
        facts["top_move_facts"] = move_description(chess.Board(data["fen_before"]), chess.Move.from_uci(best["uci"][0]))
        if best["san"][0] != data["san"]:
            fallback += f" Stockfish prefers {best['san'][0]} compared to {data['san']}. {facts['top_move_facts']}"
    if data["lines"]:
        reply = chess.Move.from_uci(data["lines"][0]["uci"][0])
        facts["top_reply_facts"] = move_description(chess.Board(data["fen"]), reply)
        fallback += " In the engine line, " + facts["top_reply_facts"]
    messages = [
        {"role": "system", "content": (
            "You are Gambit, a practical chess teacher. Lead with the concrete reason the played move helps or hurts. "
            "Explain what it changes and why that matters now, using a supplied square, piece, or legal reply as evidence. "
            "If the engine's alternative is relevant, say what it accomplishes compared to the played move. "
            "Give the learner one thing to look for on their next move. Avoid restating notation, piece travel, or engine rankings "
            "as the whole explanation. If you compare engine choices, use 'Stockfish prefers X compared to Y.' "
            "Use only supplied facts and legal lines. Qualify uncertain ideas and avoid invented tactics, forced claims, "
            "centipawns, and numerical evaluations. Keep the answer to two or three short sentences."
        )},
        {"role": "user", "content": json.dumps(facts)},
    ]
    return messages, fallback


@lru_cache(maxsize=256)
def comment(fen, uci):
    messages, fallback = comment_inputs(context(fen, uci))
    _coach_slot.acquire()
    try:
        body, model = llm.complete(messages)
        return {"body": plain_coach_text(body[:1800], fallback), "model": model}
    except llm.CoachUnavailable:
        return {"body": fallback, "model": "board-rules"}
    finally:
        _coach_slot.release()


def stream_comment(data):
    messages, fallback = comment_inputs(data)
    _coach_slot.acquire()
    sent = False
    try:
        for chunk in llm.stream(messages):
            sent = True
            yield chunk
        if not sent:
            yield fallback
    except llm.CoachUnavailable:
        if not sent:
            yield fallback
    finally:
        _coach_slot.release()


def resolve(db, analysis_id, root, moves):
    from app.models import AnalyzedMove, GameAnalysis
    run = db.get(GameAnalysis, analysis_id)
    if not run or run.status != "complete":
        raise CoachError(404, "Completed analysis not found")
    first = db.get(AnalyzedMove, (analysis_id, root + 1))
    if first:
        fen = first.fen_before
    else:
        last = db.get(AnalyzedMove, (analysis_id, root))
        if not last:
            raise CoachError(404, "Branch root not found")
        fen = last.fen_after
    board = chess.Board(fen)
    previous = None
    for uci in moves:
        try:
            move = chess.Move.from_uci(uci)
        except ValueError as exc:
            raise CoachError(422, "Invalid branch move") from exc
        if move not in board.legal_moves:
            raise CoachError(422, "Illegal branch move")
        previous = board.fen()
        board.push(move)
    return board, previous
