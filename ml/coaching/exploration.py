"""On-demand coaching for a single explored move."""
from functools import lru_cache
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


@lru_cache(maxsize=256)
def comment(fen, uci):
    data = context(fen, uci)
    fallback = data["description"]
    if data["before_lines"]:
        best = data["before_lines"][0]["san"][0]
        fallback += " Stockfish also prefers this move." if best == data["san"] else f" Stockfish instead prefers {best}."
    if data["lines"]:
        fallback += " The strongest reply starts " + data["lines"][0]["san"][0] + "."
    _coach_slot.acquire()
    try:
        evidence = {"position_before": fen, "played": data["san"], "facts": data["description"],
                    "engine_alternatives": [l["san"][:4] for l in data["before_lines"]],
                    "replies": [l["san"][:4] for l in data["lines"]]}
        import json
        messages = [{"role": "system", "content": "You are a concise chess teacher. Explain only the move just played and its concrete purpose or drawback. Use the supplied legal lines as evidence. Do not mention centipawns, numerical evaluations, future coaching steps, or invented tactics. Reply in two short sentences."},
                    {"role": "user", "content": json.dumps(evidence)}]
        body, model = llm.complete(messages, max_tokens=4096, reasoning_budget=2048, timeout=180)
        return {"body": plain_coach_text(body[:1800], fallback), "model": model}
    except llm.CoachUnavailable:
        return {"body": fallback, "model": "board-rules"}
    finally:
        _coach_slot.release()


def stream_comment(data):
    fallback = data["description"]
    if data["before_lines"]:
        best = data["before_lines"][0]["san"][0]
        fallback += " Stockfish also prefers this move." if best == data["san"] else f" Stockfish instead prefers {best}."
    if data["lines"]:
        fallback += " The strongest reply starts " + data["lines"][0]["san"][0] + "."
    evidence = {"position_before": data["fen_before"], "played": data["san"], "facts": data["description"],
                "engine_alternatives": [l["san"][:4] for l in data["before_lines"]],
                "replies": [l["san"][:4] for l in data["lines"]]}
    import json
    messages = [{"role": "system", "content": "You are a careful chess teacher. Explain only the move just played, its concrete purpose or drawback, and what the supplied legal lines support. Do not invent tactics or claim a line is forced. Do not mention centipawns or numerical evaluations. Give at most two short sentences and stay within 256 visible tokens."},
                {"role": "user", "content": json.dumps(evidence)}]
    _coach_slot.acquire()
    sent = False
    try:
        for chunk in llm.stream(messages, max_tokens=4096, reasoning_budget=2048, timeout=180):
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
