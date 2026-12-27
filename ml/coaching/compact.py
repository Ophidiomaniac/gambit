"""Compact review evidence. Each named group is a citable evidence source."""
import chess


def label(piece):
    if not piece:
        return None
    return f"{piece['colour']} {piece['piece']} {piece['square']}"


def move_info(board, move):
    piece = board.piece_at(move.from_square)
    victim = chess.PAWN if board.is_en_passant(move) else board.piece_type_at(move.to_square)
    return {"notation": board.san(move), "piece": chess.piece_name(piece.piece_type),
            "from": chess.square_name(move.from_square), "to": chess.square_name(move.to_square),
            "captures": chess.piece_name(victim) if board.is_capture(move) and victim else None,
            "promotion": chess.piece_name(move.promotion) if move.promotion else None,
            "check": board.gives_check(move), "castles": board.is_castling(move)}


def line_info(fen, moves):
    board = chess.Board(fen)
    result = []
    for raw in moves[:6]:
        move = chess.Move.from_uci(raw)
        if move not in board.legal_moves:
            break
        info = move_info(board, move)
        info["by"] = "white" if board.turn else "black"
        board.push(move)
        if board.is_checkmate():
            info["checkmate"] = True
        result.append(info)
    return result


def review_evidence(data):
    delta = data.get("move_delta") or {}
    before, after = data["before"]["fen"], data["after"]["fen"]
    board = chess.Board(before)
    played = board.parse_san(data["played"]["san"])
    old, new = delta.get("influence_before", {}), delta.get("influence_after", {})
    def changes(key):
        a = {label(p) for p in old.get(key, [])}
        b = {label(p) for p in new.get(key, [])}
        # The moved piece can change the square of a protected target only on castling.
        return {"lost": sorted(a-b), "gained": sorted(b-a), "retained": sorted(a & b)}
    def motif(item):
        out = {"type": item["kind"], "attacker": label(item.get("attacker"))}
        for key in ("front", "behind"):
            if item.get(key):
                out[key] = label(item[key])
        if item.get("targets"):
            out["targets"] = [label(p) for p in item["targets"]]
        return out
    result = {
        "board before": before,
        "board after": after,
        "current move made by": data["played"]["colour"],
        "user color": data.get("learner_colour"),
        "move made now": move_info(board, played),
        "move label": data["played"].get("label"),
        "move effects": {
            "control lost": delta.get("lost_control", []),
            "control gained": delta.get("gained_control", []),
            "attacks": changes("attacks"),
            "protection": changes("protects"),
            "new motifs": [motif(m) for m in delta.get("new_ray_motif_candidates", [])],
            "moved piece motifs": [motif(m) for m in delta.get("mover_motif_candidates", [])],
            "new pins": [f"{p['colour']} on {p['square']}" for p in delta.get("new_absolute_pins", [])],
        },
    }
    if chess.Board(after).is_check():
        result["check on opponent"] = True
    if chess.Board(after).is_checkmate():
        result["checkmate"] = True
    def compact_line(line, start):
        from ml.coaching import board_tactics
        events = line.get("events") or []
        if not events:
            return line.get("moves", [])
        position = chess.Board(start)
        moves = []
        for event in events:
            piece = event.get("piece") or {}
            item = {"by": event["colour"], "notation": event["san"],
                    "piece": piece.get("piece"), "from": piece.get("square"),
                    "to": event.get("to")}
            for key in ("captured_piece", "promotion"):
                if event.get(key):
                    item[key] = event[key]
            for key in ("check", "castling"):
                if event.get(key):
                    item[key] = True
            try:
                move = position.parse_san(event["san"])
            except ValueError:
                break
            old_rays = {repr(m) for m in board_tactics.ray_motifs(position)}
            position.push(move)
            attacks = board_tactics.influence(position, move.to_square)["attacks"]
            if attacks:
                item["attacks"] = [label(p) for p in attacks]
            motifs = list(event.get("motif_candidates") or [])
            motifs.extend(m for m in board_tactics.ray_motifs(position)
                          if repr(m) not in old_rays and m not in motifs)
            if motifs:
                item["tactical candidates"] = [motif(m) for m in motifs]
            moves.append(item)
        return moves

    # Only engine-selected lines are included. Avoid repeating the main reply.
    for name, key in (("current move's alternatives", "alternatives_from_before"),
                      ("opponent lines after", "opponent_options_from_after")):
        start = before if name == "current move's alternatives" else after
        lines = [compact_line(line, start) for line in data.get(key, [])[:3] if line.get("moves")]
        if name == "opponent lines after" and lines:
            result["main opponent line"] = lines.pop(0)
        if lines:
            result[name] = lines
    reply = data.get("hypothetical_reply_from_after")
    if reply and "main opponent line" not in result:
        result["main opponent line"] = compact_line(reply, after)
    return result


def exploration_evidence(data):
    """Use the same compact position format for live explored moves."""
    from ml.coaching import board_tactics
    before, after = data["position_before"], data["position_after"]
    def line(start, moves):
        board = chess.Board(start["fen"])
        uci = []
        for item in moves:
            try:
                move = board.parse_san(item["san"])
            except (ValueError, KeyError):
                break
            uci.append(move.uci())
            board.push(move)
        return {"moves": moves[:len(uci)], "events": board_tactics.line_events(start["fen"], uci)}
    normalized = {
        "before": before, "after": after,
        "played": {"colour": data["played"]["colour"], "san": data["played"]["san"]},
        "learner_colour": data.get("learner_colour"),
        "move_delta": data.get("move_delta"),
        "alternatives_from_before": [line(before, x) for x in data.get("alternatives_to_played_move", [])],
        "opponent_options_from_after": [line(after, x) for x in data.get("responses_after_played_move", [])],
    }
    return review_evidence(normalized)


def other_evidence(task, data):
    if task == "question" and isinstance(data.get("position"), dict):
        return {**data, "position": review_evidence(data["position"])}
    if task == "human" and isinstance(data.get("position"), dict):
        lines = []
        for line in data.get("lines", []):
            events = line.get("events", [])
            moves = [{"by": e["colour"], "notation": e["san"],
                      "piece": (e.get("piece") or {}).get("piece"),
                      "from": (e.get("piece") or {}).get("square"), "to": e.get("to"),
                      **({"captures": e["captured_piece"]} if e.get("captured_piece") else {}),
                      **({"check": True} if e.get("check") else {})} for e in events]
            lines.append({"perspective": line.get("perspective"), "moves": moves})
        return {"board": data["position"].get("fen"), "selected move": data.get("played"),
                "lines": lines}
    if task == "lesson":
        warnings = data.get("stockfish_warnings", [])
        flagged = [{"line": w.get("line"), "ply": w.get("ply"), "board": w.get("fen"),
                    "by": w.get("side"), "played": w.get("played"),
                    "alternative": w.get("alternative")} for w in warnings]
        return {"chapters": data.get("chapters", []), "engine warnings": flagged,
                "engine checks supplied": len(data.get("stockfish_checks", []))}
    if task == "opening" and isinstance(data.get("position"), str):
        board = chess.Board(data["position"])
        try:
            move = board.parse_san(data["played"])
            best = board.parse_san(data["alternative"])
            after = board.copy()
            after.push(move)
            reply = data.get("reply_to_played")
            replies = line_info(after.fen(), [after.parse_san(reply).uci()]) if reply else []
            delta = data.get("move_delta") or {}
            return {"board before": board.fen(), "board after": after.fen(),
                    "current move made by": "white" if board.turn else "black",
                    "move made now": move_info(board, move),
                    "alternative": move_info(board, best),
                    "opponent reply": replies, "opening plan": data.get("opening_plan"),
                    "control lost": delta.get("lost_control", []),
                    "control gained": delta.get("gained_control", [])}
        except (ValueError, KeyError):
            return {k: v for k, v in data.items() if k != "move_delta"}
    # Hints deliberately contain no solution or candidate moves.
    return data
