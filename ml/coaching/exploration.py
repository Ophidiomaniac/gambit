from app.review_state import engine_ready
"""On-demand coaching for a single explored move."""
from functools import lru_cache
import json
import re
import threading

import chess
import chess.engine

from app.chess_api import AnalysisRequest, analyse
from app.classification import classify, score_data
from ml.coaching import evidence, llm, coach_chain, prompts, board_tactics
from ml.coaching.move_facts import describe_move
from ml.coaching.service import CoachError

_coach_slot = threading.BoundedSemaphore(1)


def plain_coach_text(text, fallback):
    """Keep engine metrics out of learner-facing explanations, including older lessons."""
    text = re.sub(r"\bIn the suggested line,\s*", "", text, flags=re.I)
    text = re.sub(r"\s+in the suggested line\b", "", text, flags=re.I)
    sentences = re.split(r"(?<=[.!?])\s+", text)
    clean = [s for s in sentences if not re.search(r"\b(?:centipawns?|cp)\b|(?<!\w)[+\u2212-]\d+(?:\.\d+)?", s, re.I)]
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


def scored_line(line):
    value = chess.engine.Mate(line["mate"]) if line.get("mate") is not None else chess.engine.Cp(line.get("cp") or 0)
    return {**score_data(chess.engine.PovScore(value, chess.WHITE)), "uci": line.get("uci", [])}


def terminal_score(board):
    if board.is_checkmate():
        return score_data(chess.engine.PovScore(chess.engine.Mate(0), board.turn))
    return score_data(chess.engine.PovScore(chess.engine.Cp(0), chess.WHITE))


# Reuse the position after one explored move as the position before the next.
# Striped locks also prevent simultaneous requests from searching the same FEN twice.
_position_locks = [threading.Lock() for _ in range(32)]


@lru_cache(maxsize=1024)
def _cached_position_analysis(fen):
    return analyse(AnalysisRequest(fen=fen, seconds=.3))


def position_analysis(fen):
    with _position_locks[hash(fen) % len(_position_locks)]:
        return _cached_position_analysis(fen)


@lru_cache(maxsize=256)
def context(fen, uci):
    try:
        board = chess.Board(fen)
        move = chess.Move.from_uci(uci)
    except ValueError as exc:
        raise CoachError(422, "Invalid move or position") from exc
    if not board.is_valid() or move not in board.legal_moves:
        raise CoachError(422, "The move must be legal")
    before_result = position_analysis(board.fen())
    before_lines = clean_lines(before_result)
    description = move_description(board, move)
    played_san = board.san(move)
    after = board.copy(stack=False)
    after.push(move)
    after_result = {"lines": []} if after.is_game_over() else position_analysis(after.fen())
    scored = [scored_line(line) for line in before_result["lines"] if line.get("uci")]
    after_score = scored_line(after_result["lines"][0]) if after_result["lines"] else terminal_score(after)
    label = classify(board, move, scored[0], after_score, scored)[0] if scored else None
    return {"fen": after.fen(), "fen_before": fen, "san": played_san, "description": description,
            "before_lines": before_lines, "lines": clean_lines(after_result), "label": label, "score": after_score}


def comment_inputs(data, learner_colour=None):
    fallback = data["description"]
    before = chess.Board(data["fen_before"])
    after = chess.Board(data["fen"])
    mover = chess.COLOR_NAMES[before.turn]
    responder = chess.COLOR_NAMES[after.turn]
    facts = {
        "learner_colour": learner_colour,
        "position_before": prompts.board_snapshot(data["fen_before"]),
        "position_after": prompts.board_snapshot(data["fen"]),
        "move_delta": board_tactics.move_delta(before, before.parse_san(data["san"]), include_replies=False),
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
    messages = [{"role": "system", "content": coach_chain.system_prompt("inference", "exploration")},
                {"role": "user", "content": json.dumps(facts)}]
    return messages, fallback




@lru_cache(maxsize=256)
def comment(fen, uci):
    messages, fallback = comment_inputs(context(fen, uci))
    _coach_slot.acquire()
    try:
        body, model = coach_chain.generate("exploration", json.loads(messages[-1]["content"]))
        return {"body": plain_coach_text(body[:1800], fallback), "model": model}
    except llm.CoachUnavailable:
        return {"body": fallback, "model": "board-rules"}
    finally:
        _coach_slot.release()


def hint_inputs(data, learner_colour=None):
    """Provide concepts for a retry without sending candidate moves or variations to the model."""
    before = chess.Board(data["fen_before"])
    after = chess.Board(data["fen"])
    best_uci = data["before_lines"][0]["uci"][0] if data["before_lines"] else None
    cues = []
    if best_uci:
        best = chess.Move.from_uci(best_uci)
        if best in before.legal_moves:
            best_board = before.copy(stack=False)
            best_board.push(best)
            colour = before.turn
            centre = (chess.D4, chess.E4, chess.D5, chess.E5)
            if any(best_board.is_attacked_by(colour, sq) and not after.is_attacked_by(colour, sq) for sq in centre):
                cues.append("Look for stronger central control.")
            if before.gives_check(best):
                cues.append("Consider forcing checks.")
            if before.is_capture(best):
                cues.append("Inspect available captures and the resulting exchanges.")
            if before.piece_type_at(best.from_square) in (chess.KNIGHT, chess.BISHOP) and chess.square_rank(best.from_square) == (0 if colour else 7):
                cues.append("Consider developing a minor piece.")
            if before.is_castling(best):
                cues.append("Consider king safety.")
    facts = {"learner_colour": learner_colour, "side_to_move": chess.COLOR_NAMES[before.turn],
             "board_before": before.fen(), "board_after": after.fen(),
             "attempt": data["san"], "attempt_effects": data["description"],
             "conceptual_hints": cues or ["Look for a move that improves piece activity or meets a threat."]}
    messages = [{"role": "system", "content": coach_chain.system_prompt("inference", "hint")},
                {"role": "user", "content": json.dumps(facts)}]
    return messages


def stream_hint(data, learner_colour=None):
    messages = hint_inputs(data, learner_colour)
    # Check complete words before streaming hints to avoid disclosing moves.
    forbidden = {line["san"][0] for line in data["before_lines"] if line["san"] and line["san"][0] != data["san"]}
    forbidden.update(line["uci"][0] for line in data["before_lines"] if line["uci"])
    forbidden.update(line["uci"][0][2:4] for line in data["before_lines"] if line["uci"])
    forbidden.discard(data["san"])
    import re
    pattern = re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(re.escape(m) for m in forbidden) + r")(?![A-Za-z0-9])") if forbidden else None
    _coach_slot.acquire()
    pending = ""
    try:
        for chunk in coach_chain.stream("hint", json.loads(messages[-1]["content"])):
            if chunk is llm.STREAM_RESET:
                pending = ""
                yield chunk
                continue
            pending += chunk
            # Hold the last incomplete word so a move split across deltas
            # cannot appear on the screen before the disclosure check.
            boundary = max(pending.rfind(" "), pending.rfind("\n"), pending.rfind("\t"))
            if boundary < 0:
                continue
            ready, pending = pending[:boundary + 1], pending[boundary + 1:]
            if pattern and pattern.search(ready):
                raise llm.CoachUnavailable("Coach could not produce a safe hint. Please try again.")
            yield ready
        if pending:
            if pattern and pattern.search(pending):
                raise llm.CoachUnavailable("Coach could not produce a safe hint. Please try again.")
            yield pending
    finally:
        _coach_slot.release()


def stream_comment(data, learner_colour=None):
    messages, fallback = comment_inputs(data, learner_colour)
    _coach_slot.acquire()
    try:
        yield from coach_chain.stream("exploration", json.loads(messages[-1]["content"]))
    finally:
        _coach_slot.release()


def resolve(db, analysis_id, root, moves):
    from app.models import AnalyzedMove, GameAnalysis
    run = db.get(GameAnalysis, analysis_id)
    if not engine_ready(run):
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
