"""Optional Maia-3 UCI adapter. Stockfish remains the source of position evaluations."""
import os
import sys
import threading
from pathlib import Path

import chess
import chess.engine

from ml.coaching.service import CoachError

_lock = threading.Lock()
_engine = None


def checkpoint():
    return Path(os.environ.get("GAMBIT_MAIA_CHECKPOINT", "/assets/Models/Maia3/maia3-5m.pt"))


def status():
    import importlib.util
    installed = importlib.util.find_spec("maia3") is not None
    present = checkpoint().is_file()
    return {"available": installed and present, "installed": installed, "checkpoint": present}


def close():
    global _engine
    if _engine is not None:
        try:
            _engine.quit()
        except Exception:
            _engine.close()
        _engine = None



def predict(fen, self_elo, opponent_elo, count=3, sample=False, temperature=1.0):
    global _engine
    try:
        board = chess.Board(fen)
    except ValueError as exc:
        raise CoachError(422, "Invalid position") from exc
    if not board.is_valid() or board.is_game_over():
        raise CoachError(422, "A playable chess position is required")
    if not status()["available"]:
        raise CoachError(503, "Maia is not installed or its checkpoint is missing. See the setup guide.")
    with _lock:
        try:
            if _engine is None:
                threads = os.environ.get("GAMBIT_MAIA_THREADS", "1")
                env = {**os.environ, "OMP_NUM_THREADS": threads, "MKL_NUM_THREADS": threads}
                _engine = chess.engine.SimpleEngine.popen_uci([
                    sys.executable, "-m", "maia3.uci", "--model", "maia3-5m",
                    "--checkpoint-path", str(checkpoint()), "--device", "cpu", "--no-use-amp",
                ], timeout=90, env=env)
            _engine.configure({"SelfElo": self_elo, "OppoElo": opponent_elo, "Temperature": temperature if sample else 0.0, "TopP": .95 if sample else 1.0})
            if sample:
                # Maia emits ranked PVs separately from its sampled UCI bestmove.
                # Reading the first PV would silently discard the sample.
                result = _engine.play(board, chess.engine.Limit(nodes=1))
                move = result.move
                moves = [{"uci": move.uci(), "san": board.san(move)}] if move and move in board.legal_moves else []
                return {"moves": moves, "self_elo": self_elo, "opponent_elo": opponent_elo, "model": "Maia-3 5M"}
            infos = _engine.analyse(board, chess.engine.Limit(nodes=1), multipv=count)
            moves = []
            for info in infos:
                pv = info.get("pv", [])
                if pv and pv[0] in board.legal_moves:
                    moves.append({"uci": pv[0].uci(), "san": board.san(pv[0])})
            return {"moves": moves, "self_elo": self_elo, "opponent_elo": opponent_elo, "model": "Maia-3 5M"}
        except (OSError, TimeoutError, chess.engine.EngineError, ValueError) as exc:
            close()
            raise CoachError(503, "Maia could not analyse this position") from exc
