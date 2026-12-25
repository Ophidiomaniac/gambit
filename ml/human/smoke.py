"""Verify local Maia inference without downloading anything."""
import chess
from ml.human import maia

if __name__ == "__main__":
    assert maia.status()["available"], "Maia package or checkpoint is missing"
    for elo in (2600, 1500):
        result = maia.predict(chess.STARTING_FEN, elo, elo, count=3)
        moves = [item["uci"] for item in result["moves"]]
        assert len(moves) == 3 and len(set(moves)) == 3
        assert all(chess.Move.from_uci(move) in chess.Board().legal_moves for move in moves)
        print(elo, [item["san"] for item in result["moves"]], flush=True)
    maia.close()
