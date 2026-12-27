import asyncio
import json
import unittest
from unittest.mock import patch

import chess

from app.board_human_api import BoardHumanRequest, board_human_lines
from app.live_quality import LiveQualityRequest, live_quality


class Connected:
    async def is_disconnected(self):
        return False


def fake_predict(fen, elo, opponent, count=3):
    board = chess.Board(fen)
    return {"moves": [{"uci": m.uci()} for m in list(board.legal_moves)[:count]]}


class BoardEngineTests(unittest.TestCase):
    def test_lines_are_legal_and_extend_to_four_moves(self):
        async def collect():
            response = board_human_lines(BoardHumanRequest(fen=chess.STARTING_FEN, mode="high"), Connected(), None)
            return [json.loads(part) async for part in response.body_iterator]

        with patch("app.board_human_api.candidates", side_effect=lambda f, e, n: tuple(
            m["uci"] for m in fake_predict(f, e, e, n)["moves"])):
            events = asyncio.run(collect())
        self.assertEqual(events[-1]["elo"], 2600)
        self.assertEqual(len(events[-1]["lines"]), 3)
        for line in events[-1]["lines"]:
            board = chess.Board()
            self.assertEqual(len(line["uci"]), 8)
            for san, uci in zip(line["san"], line["uci"]):
                move = chess.Move.from_uci(uci)
                self.assertEqual(board.san(move), san)
                board.push(move)

    def test_live_quality_uses_the_movers_position(self):
        result = live_quality(LiveQualityRequest(
            fen=chess.STARTING_FEN, uci="e2e4",
            before=[{"cp": 25, "uci": ["e2e4", "e7e5"]}],
            after={"cp": 25}))
        self.assertEqual(result, {"label": "Book", "square": "e4"})
