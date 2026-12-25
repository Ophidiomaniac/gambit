"""Summarize observable changes along a legal engine continuation."""
import chess

from ml.coaching.strategy import changes, snapshot

FEATURES = {"material", "king_shield_pawns", "king_zone_attacked_squares", "central_squares_attacked",
            "minors_on_home_squares", "open_files", "semi_open_files", "isolated_pawns", "passed_pawns"}


def along(board, moves, limit=6):
    cursor = board.copy(stack=False)
    initial = snapshot(cursor)
    result = []
    for ply, raw in enumerate(moves[:limit], 1):
        try:
            move = chess.Move.from_uci(raw)
        except ValueError:
            break
        if move not in cursor.legal_moves:
            break
        cursor.push(move)
        if ply in (2, 4, 6):
            diff = changes(initial, snapshot(cursor))
            compact = {colour: {key: value for key, value in fields.items() if key in FEATURES}
                       for colour, fields in diff.items()}
            result.append({"after_plies": ply, "changes": {c: v for c, v in compact.items() if v}})
    return result
