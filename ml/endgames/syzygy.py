"""Local Syzygy probing and Stockfish configuration."""
from functools import lru_cache
import os
from pathlib import Path
import threading

import chess
import chess.syzygy

from ml.endgames.download import MANIFEST_HASH

_lock = threading.Lock()
_tables = None
_table_path = None


def directory():
    return Path(os.environ.get("SYZYGY_PATH", "/assets/Tablebases/Syzygy"))


def installed_path():
    path = directory()
    try:
        if (path / ".verified-345").read_text(encoding="ascii").strip() == MANIFEST_HASH:
            return str(path)
    except OSError:
        pass
    return None


def engine_options(engine, options, board=None):
    """Enable tablebases only after a complete, verified installation."""
    result = dict(options)
    path = installed_path()
    # Scanning a mounted table directory can be expensive. Most positions
    # cannot reach a five-piece ending during a short search.
    if board is not None and len(board.piece_map()) > 7:
        return result
    if path and "SyzygyPath" in engine.options:
        result["SyzygyPath"] = path
        if "Syzygy50MoveRule" in engine.options:
            result["Syzygy50MoveRule"] = True
    return result


def tables():
    global _tables, _table_path
    path = installed_path()
    if not path:
        return None
    with _lock:
        if _tables is None or _table_path != path:
            if _tables is not None:
                _tables.close()
            _tables = chess.syzygy.open_tablebase(path, max_fds=64)
            _table_path = path
        return _tables


def close():
    global _tables, _table_path
    with _lock:
        if _tables is not None:
            _tables.close()
        _tables = _table_path = None


def probe(board, table=None):
    count = len(board.piece_map())
    if count > 5 or board.castling_rights or board.chess960:
        return {"status": "ineligible"}
    table = table or tables()
    if table is None:
        return {"status": "unavailable"}
    try:
        wdl = table.probe_wdl(board)
        dtz = table.probe_dtz(board)
        moves = []
        for move in board.legal_moves:
            san, zeroing = board.san(move), board.is_zeroing(move)
            child = board.copy(stack=False)
            child.push(move)
            child_wdl = -table.probe_wdl(child)
            child_dtz = table.probe_dtz(child)
            distance = 1 if zeroing else abs(child_dtz) + 1
            moves.append({"uci": move.uci(), "san": san, "wdl": child_wdl,
                          "distance": distance})
        # Prefer preserving the result; shorten wins and delay losses.
        moves.sort(key=lambda m: (-m["wdl"], m["distance"] if m["wdl"] > 0
                                  else -m["distance"] if m["wdl"] < 0 else 0, m["uci"]))
        moves = [m for m in moves if m["wdl"] == wdl]
        return {"status": "ready", "wdl": wdl, "dtz": dtz, "turn": "white" if board.turn else "black",
                "halfmove_clock": board.halfmove_clock,
                "fifty_move_claim": board.can_claim_fifty_moves(), "moves": moves[:5]}
    except (KeyError, OSError, ValueError):
        return {"status": "missing_tables"}
