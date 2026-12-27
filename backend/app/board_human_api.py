"""Transient Maia continuations for the self-analysis board."""
import asyncio
import json
from functools import lru_cache
from typing import Literal

import chess
from fastapi import Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.chess_api import router, board_from_fen
from app.database import get_db
from ml.coaching.human_steps import current_rating
from ml.coaching.service import CoachError
from ml.human import maia


class BoardHumanRequest(BaseModel):
    fen: str = Field(max_length=200)
    mode: Literal["high", "mine"]


@lru_cache(maxsize=4096)
def candidates(fen: str, elo: int, count: int) -> tuple[str, ...]:
    result = maia.predict(fen, elo, elo, count=count)
    return tuple(move["uci"] for move in result["moves"])


def append_move(board: chess.Board, line: dict, uci: str) -> bool:
    try:
        move = chess.Move.from_uci(uci)
        if move not in board.legal_moves:
            return False
        line["san"].append(board.san(move))
        line["uci"].append(uci)
        board.push(move)
        return True
    except ValueError:
        return False


@router.post("/board-human-lines")
def board_human_lines(body: BoardHumanRequest, request: Request, db: Session = Depends(get_db)):
    board = board_from_fen(body.fen)
    elo = 2600 if body.mode == "high" else current_rating(db)

    async def events():
        def event(data):
            return json.dumps(data) + "\n"

        if board.is_game_over():
            yield event({"type": "update", "elo": elo, "lines": []})
            return
        try:
            roots = await asyncio.to_thread(candidates, board.fen(), elo, 3)
            lines = []
            cursors = []
            for uci in roots[:3]:
                cursor = board.copy(stack=False)
                line = {"san": [], "uci": []}
                if append_move(cursor, line, uci):
                    lines.append(line)
                    cursors.append(cursor)
            yield event({"type": "update", "elo": elo, "lines": lines})
            # Extend each candidate independently. A disconnected board stops work
            # before starting another prediction.
            for index, cursor in enumerate(cursors):
                while len(lines[index]["uci"]) < 8 and not cursor.is_game_over():
                    if await request.is_disconnected():
                        return
                    options = await asyncio.to_thread(candidates, cursor.fen(), elo, 1)
                    if not options or not append_move(cursor, lines[index], options[0]):
                        break
                yield event({"type": "update", "elo": elo, "lines": lines})
        except CoachError as exc:
            yield event({"type": "error", "message": str(exc)})

    return StreamingResponse(events(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
