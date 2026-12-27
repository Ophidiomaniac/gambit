
"""Provisional classifications for moves on the self-analysis board."""
import chess
import chess.engine
from pydantic import BaseModel, Field
from fastapi import HTTPException

from app.chess_api import router, board_from_fen
from app.classification import classify, score_data


class LiveScore(BaseModel):
    cp: int | None = Field(default=None, ge=-100000, le=100000)
    mate: int | None = Field(default=None, ge=-1000, le=1000)


class LiveLine(LiveScore):
    uci: list[str] = Field(max_length=8)


class LiveQualityRequest(BaseModel):
    fen: str = Field(max_length=200)
    uci: str = Field(pattern=r"^[a-h][1-8][a-h][1-8][qrbn]?$")
    before: list[LiveLine] = Field(min_length=1, max_length=3)
    after: LiveScore


def white_score(data):
    value = chess.engine.Mate(data.mate) if data.mate is not None else chess.engine.Cp(data.cp or 0)
    return score_data(chess.engine.PovScore(value, chess.WHITE))


@router.post("/live-quality")
def live_quality(body: LiveQualityRequest):
    board = board_from_fen(body.fen)
    try:
        move = chess.Move.from_uci(body.uci)
        if move not in board.legal_moves:
            raise ValueError("Illegal move")
        lines = []
        for line in body.before:
            cursor = board.copy(stack=False)
            for uci in line.uci:
                cursor.push_uci(uci)
            lines.append({**white_score(line), "uci": line.uci})
        label, _, _ = classify(board, move, white_score(body.before[0]), white_score(body.after), lines)
        return {"label": label, "square": body.uci[2:4]}
    except ValueError as exc:
        raise HTTPException(422, detail="Invalid move or variation") from exc
