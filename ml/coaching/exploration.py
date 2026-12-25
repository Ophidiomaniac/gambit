"""On-demand coaching for a single explored move."""
from functools import lru_cache
import json
import re
import threading

import chess

from app.chess_api import AnalysisRequest, analyse
from ml.coaching import evidence, llm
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


def comment_inputs(data, learner_colour=None):
    fallback = data["description"]
    before = chess.Board(data["fen_before"])
    after = chess.Board(data["fen"])
    mover = chess.COLOR_NAMES[before.turn]
    responder = chess.COLOR_NAMES[after.turn]
    facts = {
        "learner_colour": learner_colour,
        "position_before": data["fen_before"],
        "played": {"colour": mover, "san": data["san"], "facts": data["description"]},
        "alternatives_to_played_move": [evidence.coloured_line(data["fen_before"], line["uci"])
                                        for line in data["before_lines"]],
        "responses_after_played_move": [evidence.coloured_line(data["fen"], line["uci"])
                                        for line in data["lines"]],
    }
    if data["before_lines"]:
        best = data["before_lines"][0]
        best_description = move_description(before, chess.Move.from_uci(best["uci"][0]))
        facts["top_alternative"] = {"colour": mover, "san": best["san"][0], "facts": best_description}
        if best["san"][0] != data["san"]:
            fallback += f" For {mover.title()}, Stockfish prefers {best['san'][0]} compared to {data['san']}. {best_description}"
    if data["lines"]:
        reply = chess.Move.from_uci(data["lines"][0]["uci"][0])
        reply_description = move_description(after, reply)
        facts["top_response"] = {"colour": responder, "san": after.san(reply), "facts": reply_description}
        fallback += f" {responder.title()} can reply with {after.san(reply)}. {reply_description}"
    messages = [
        {"role": "system", "content": (
            "You are Gambit, a practical chess teacher. Lead with the concrete reason the played move helps or hurts. "
            "Explain what it changes and why that matters now, using a supplied square, piece, or legal reply as evidence. "
            "Use the supplied colour labels. Say 'you' only for the learner's colour. If the learner's colour is unknown, "
            "name White or Black. For a Stockfish preference comparison, X must be the first move in top_alternative "
            "and Y must be played. They share the same side and starting position. Say 'Stockfish prefers X compared to Y.' "
            "A response after the played move is by the other colour. Introduce it separately, such as 'Black can reply with X.' "
            "Never compare a reply or a later move in a continuation with the played move. "
            "End when the reason is clear. Add a final sentence only if it gives a concrete consequence backed by the position, "
            "such as what a specific reply threatens, which square becomes available, or what the alternative protects. "
            "Avoid generic warnings such as 'watch out for how the opponent moves their piece' and skip routine closing tips. "
            "Avoid restating notation, piece travel, or engine rankings as the whole explanation. "
            "Use only supplied facts and legal lines. Qualify uncertain ideas and avoid invented tactics, forced claims, "
            "centipawns, and numerical evaluations. Use up to three short sentences."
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


def stream_comment(data, learner_colour=None):
    messages, fallback = comment_inputs(data, learner_colour)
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
