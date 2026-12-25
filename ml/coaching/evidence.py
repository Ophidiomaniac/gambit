import chess

VERSION = "1"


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


def position_evidence(move, next_move=None):
    board = chess.Board(move.fen_before)
    played = chess.Move.from_uci(move.uci)
    if played not in board.legal_moves:
        raise ValueError("Stored move is not legal")
    tags = []
    if move.forced:
        tags.append("forced")
    elif move.label.lower() in ("mistake", "blunder", "inaccuracy", "miss"):
        tags.append("move_accuracy")
        if move.cp_loss >= 200:
            tags.append("major_evaluation_drop")
    if board.gives_check(played):
        tags.append("check")
    if board.is_capture(played):
        tags.append("capture")
    lines = []
    for line in (move.lines or [])[:3]:
        pv = variation(move.fen_before, line.get("uci", []))
        if pv["uci"]:
            lines.append({**pv, "cp": line.get("cp"), "mate": line.get("mate")})
    reply = None
    if next_move and next_move.fen_before == move.fen_after and next_move.lines:
        pv = variation(move.fen_after, next_move.lines[0].get("uci", []))
        if pv["uci"]:
            reply = pv
    return {"version": VERSION, "fen": move.fen_before, "after_fen": move.fen_after,
            "move": move.san, "colour": move.colour, "number": move.move_number,
            "label": move.label, "cp_loss": move.cp_loss, "tags": tags,
            "before": move.before_score, "after": move.after_score,
            "lines": lines, "reply": reply}
