import json
import re

from ml.coaching.evidence import coloured_line, capture_facts
from ml.coaching import board_tactics
VERSION = "coach-v7"


def future_wording(text, facts):
    """Correct common past-tense descriptions of labelled engine suggestions."""
    candidates = set()
    for line in facts.get("lines", []):
        candidates.update((m["colour"], m["san"]) for m in coloured_line(facts["fen"], line["uci"]))
    if facts.get("reply"):
        candidates.update((m["colour"], m["san"]) for m in coloured_line(facts["after_fen"], facts["reply"]["uci"]))
    candidates.discard((facts.get("colour"), facts.get("move")))
    for colour, san in sorted(candidates, key=lambda item: -len(item[1])):
        pattern = (r"(?:(?:In the (?:recorded|actual) game,?\s*)?)\b(" + re.escape(colour)
                   + r")\s+(?:then\s+)?(played|responded with|replied with)\s+"
                   + re.escape(san) + r"(?![A-Za-z0-9])")
        def replace(match):
            verb = "can play" if match.group(2).lower() == "played" else "can respond with"
            return match.group(1).capitalize() + " " + verb + " " + san
        text = re.sub(pattern, replace, text, flags=re.IGNORECASE)
    return text


def messages(evidence, history, question):
    from ml.coaching.coach_chain import system_prompt
    system = system_prompt("inference", "question")
    compact = dict(evidence)
    compact.pop("game_next_move", None)
    mover = evidence.get("colour")
    compact["position_roles"] = {
        "recorded_move_colour": mover,
        "alternatives_from_before_move_colour": mover,
        "reply_from_after_move_colour": "black" if mover == "white" else "white" if mover == "black" else None,
    }
    for key in ("before", "after"):
        score = evidence[key]
        mate = score.get("mate")
        compact[key] = ({"mate_for": "white" if mate > 0 else "black", "mate_distance": abs(mate)}
                        if mate is not None else {"white_advantage_cp": score.get("cp")})
    if any(evidence[key].get("mate") is not None for key in ("before", "after")):
        compact["cp_loss"] = None
    compact["lines"] = [{"moves": coloured_line(evidence["fen"], line["uci"], limit=6),
                         "capture_facts": line.get("capture_facts"),
                         "cp": line.get("cp"), "mate": line.get("mate")}
                        for line in evidence["lines"][:2]]
    compact["future_engine_reply"] = None
    if evidence.get("reply"):
        compact["future_engine_reply"] = {
            "status": "hypothetical_future_option_after_played_move",
            "moves": coloured_line(evidence["after_fen"], evidence["reply"]["uci"]),
        }
    compact.pop("reply", None)
    context = json.dumps(compact, separators=(",", ":"))
    result = [{"role": "system", "content": system}]
    result.extend({"role": item.role, "content": item.content[:1400]} for item in history[-4:])
    result.append({"role": "user", "content":
        "Position evidence (JSON): " + context + "\n\nQuestion: " + question})
    return result


def board_snapshot(fen):
    """A human-readable inventory alongside the exact FEN."""
    import chess
    board = chess.Board(fen)
    pieces = {"white": {}, "black": {}}
    for square, piece in sorted(board.piece_map().items()):
        side = "white" if piece.color else "black"
        pieces[side].setdefault(chess.piece_name(piece.piece_type), []).append(chess.square_name(square))
    return {"fen": fen, "side_to_move": "white" if board.turn else "black", "pieces": pieces,
            "castling_rights": board.castling_xfen(),
            "en_passant_square": chess.square_name(board.ep_square) if board.ep_square is not None else None}


def review_data(facts):
    before, after = facts["fen"], facts["after_fen"]
    import chess
    board = chess.Board(before)
    played = board.parse_san(facts["move"])
    lines = [{"moves": coloured_line(before, line["uci"], limit=6),
              "events": board_tactics.line_events(before, line["uci"]),
              "capture_facts": line.get("capture_facts")} for line in facts.get("lines", [])[:2]]
    reply = facts.get("reply")
    context = {
        "before": board_snapshot(before), "after": board_snapshot(after),
        "played": {"colour": facts["colour"], "san": facts["move"], "label": facts["label"],
                   "facts": facts.get("played_move_facts")},
        "learner_colour": facts.get("learner_colour"),
        "move_delta": board_tactics.move_delta(board, played, include_replies=False),
        "alternative_facts": facts.get("best_move_facts"),
        "alternatives_from_before": lines,
        "opponent_options_from_after": [
            {"moves": coloured_line(after, line["uci"], limit=6),
             "events": board_tactics.line_events(after, line["uci"])}
            for line in facts.get("reply_options", []) if line.get("uci")
        ],
        "hypothetical_reply_from_after": {
            "moves": coloured_line(after, reply["uci"], limit=6),
            "capture_facts": capture_facts(after, reply["uci"][:6]),
            "events": board_tactics.line_events(after, reply["uci"]),
        } if reply else None,
    }
    return context


def review_messages(facts):
    from ml.coaching.coach_chain import system_prompt
    return [{"role": "system", "content": system_prompt("inference", "review")},
            {"role": "user", "content": json.dumps(review_data(facts), separators=(",", ":"))}]
