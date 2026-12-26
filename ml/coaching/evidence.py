import chess

from ml.coaching.tactics import clues
from ml.coaching.strategy import compare, continuation
from ml.coaching.pressure import move_pressure
from ml.coaching.move_facts import describe_move
from ml.coaching.milestones import along

VERSION = "4"


def capture_facts(fen, moves):
    """Summarize verified captures and checks from one legal engine line."""
    board = chess.Board(fen)
    result = {"white_captures": [], "black_captures": [], "checks": []}
    for raw in moves:
        move = chess.Move.from_uci(raw)
        if move not in board.legal_moves:
            break
        colour = chess.COLOR_NAMES[board.turn]
        if board.is_capture(move):
            victim = chess.PAWN if board.is_en_passant(move) else board.piece_type_at(move.to_square)
            if victim:
                result[colour + "_captures"].append(chess.piece_name(victim))
        gives_check = board.gives_check(move)
        san = board.san(move)
        board.push(move)
        if gives_check:
            result["checks"].append({"colour": colour, "move": san})
    return result


def variation(fen, moves, limit=8):
    """Return only legal, reproducible moves from the stored engine PV."""
    board = chess.Board(fen)
    san, uci = [], []
    for raw in moves[:limit]:
        try:
            move = chess.Move.from_uci(raw)
        except ValueError:
            break
        if move not in board.legal_moves:
            break
        san.append(board.san(move))
        uci.append(raw)
        board.push(move)
    return {"san": san, "uci": uci}


def coloured_line(fen, moves, limit=4):
    turn = chess.Board(fen).turn
    line = []
    for san in variation(fen, moves, limit)["san"]:
        line.append({"colour": chess.COLOR_NAMES[turn], "san": san})
        turn = not turn
    return line


def position_evidence(move, next_move=None, rich=False):
    board = chess.Board(move.fen_before)
    played = chess.Move.from_uci(move.uci)
    if played not in board.legal_moves:
        raise ValueError("Stored move is not legal")
    inaccurate = not move.forced and move.label.lower() in ("mistake", "blunder", "inaccuracy", "miss")
    lines = []
    for line in (move.lines or [])[:3]:
        pv = variation(move.fen_before, line.get("uci", []))
        if pv["uci"]:
            lines.append({**pv, "cp": line.get("cp"), "mate": line.get("mate"),
                          "capture_facts": capture_facts(move.fen_before, pv["uci"])})
    hints = clues(board, played, lines[0]["uci"][0] if lines else None, inaccurate)
    tags = []
    if move.forced:
        tags.append("forced")
    if inaccurate:
        tags.extend(["move_accuracy", hints["phase"]])
        if move.cp_loss >= 200:
            tags.append("major_evaluation_drop")
        if "undefended_target" in hints:
            tags.append("undefended_piece")
        if "best_move_fork_targets" in hints:
            tags.append("missed_fork_candidate")
    reply = None
    game_next_move = None
    # Alternatives in lines start before the recorded move. Replies start
    # after it, even when the recorded game ends at this move.
    reply_lines = getattr(move, "after_lines", None) or (next_move.lines if next_move and next_move.fen_before == move.fen_after else [])
    if reply_lines:
        pv = variation(move.fen_after, reply_lines[0].get("uci", []))
        if pv["uci"]:
            reply = pv
    if next_move and next_move.fen_before == move.fen_after:
        try:
            actual = chess.Move.from_uci(next_move.uci)
            after_board = chess.Board(move.fen_after)
            if actual in after_board.legal_moves:
                game_next_move = {"status": "actually_played_later", "colour": next_move.colour,
                                  "san": after_board.san(actual), "move_number": next_move.move_number}
        except ValueError:
            pass
    result = {"version": VERSION, "fen": move.fen_before, "after_fen": move.fen_after,
            "move": move.san, "colour": move.colour, "number": move.move_number,
            "played_move_status": "already_played_in_recorded_game",
            "label": move.label, "cp_loss": move.cp_loss, "tags": tags, "clues": hints,
            "before": move.before_score, "after": move.after_score, "game_next_move": game_next_move,
            "lines": lines, "reply": reply}

    if rich:
        result["played_move_facts"] = describe_move(board, played)
        result["played_is_top_engine_move"] = bool(lines and lines[0]["uci"][0] == played.uci())
        result["played_pressure"] = move_pressure(board, played)
        if lines:
            best = chess.Move.from_uci(lines[0]["uci"][0])
            if best != played:
                result["best_move_facts"] = describe_move(board, best)
                result["best_pressure"] = move_pressure(board, best)
        result["strategy"] = compare(board, played, lines[0]["uci"][0] if lines else None,
                                     reply["uci"] if reply else [])
        result["best_line_events"] = continuation(board, lines[0]["uci"] if lines else [])
        result["best_line_milestones"] = along(board, lines[0]["uci"] if lines else [])
        if reply:
            played_board = board.copy(stack=False)
            played_board.push(played)
            result["played_reply_milestones"] = along(played_board, reply["uci"])
    return result
