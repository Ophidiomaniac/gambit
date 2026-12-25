"""On-demand, rate-limited master opening examples from Lichess."""
import json
import os
import threading
import time
from functools import lru_cache
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import chess
from ml.coaching.service import CoachError

_lock = threading.Lock()
_retry_after = 0.0


@lru_cache(maxsize=256)
def _lookup(fen):
    global _retry_after
    with _lock:
        if time.monotonic() < _retry_after:
            raise CoachError(503, "Lichess rate limit reached. Try again in a minute.")
        headers = {"User-Agent": "Gambit/1.0 chess study", "Accept": "application/json"}
        token = os.environ.get("LICHESS_EXPLORER_TOKEN")
        if token:
            headers["Authorization"] = "Bearer " + token
        url = "https://explorer.lichess.ovh/masters?" + urlencode({"fen": fen, "moves": 5, "topGames": 4})
        try:
            with urlopen(Request(url, headers=headers), timeout=12) as response:
                data = json.loads(response.read(250000))
        except HTTPError as exc:
            if exc.code == 429:
                _retry_after = time.monotonic() + 60
            raise CoachError(503, "Lichess explorer is unavailable or requires authentication") from exc
        except (URLError, TimeoutError, ValueError) as exc:
            raise CoachError(503, "Lichess explorer is unavailable") from exc
    return data


def lookup(fen):
    try:
        board = chess.Board(fen)
    except ValueError as exc:
        raise CoachError(422, "Invalid position") from exc
    if not board.is_valid() or board.fullmove_number > 20:
        raise CoachError(422, "Master examples are available for opening positions through move 20")
    data = _lookup(board.fen())
    moves = []
    for item in data.get("moves", []):
        try:
            move = chess.Move.from_uci(item["uci"])
            if move in board.legal_moves:
                moves.append({"uci": move.uci(), "san": board.san(move),
                              "games": sum(item.get(k, 0) for k in ("white", "draws", "black"))})
        except (ValueError, KeyError):
            continue
    games = []
    for game in data.get("topGames", []):
        identifier = game.get("id", "")
        if len(identifier) == 8 and identifier.isalnum():
            games.append({"id": identifier, "white": game.get("white", {}).get("name", "White"),
                          "black": game.get("black", {}).get("name", "Black"), "year": game.get("year")})
    return {"moves": moves, "games": games, "source": "Lichess Masters"}
