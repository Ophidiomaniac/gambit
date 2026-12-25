import io
import json
import time
import os
import threading

import chess
import chess.engine
import chess.pgn
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/chess", tags=["chess"])
engine_slot = threading.BoundedSemaphore(1)


class LoadRequest(BaseModel):
    pgn: str | None = Field(default=None, max_length=200_000)
    fen: str | None = Field(default=None, max_length=200)


class PositionRequest(BaseModel):
    fen: str = Field(max_length=200)


class LineRequest(PositionRequest):
    moves: list[str] = Field(max_length=200)


class StreamRequest(PositionRequest):
    max_depth: int = Field(default=25, ge=10, le=25)


class AnalysisRequest(PositionRequest):
    seconds: float = Field(default=1, ge=0.1, le=5)
    multipv: int = Field(default=3, ge=1, le=3)


def board_from_fen(fen: str) -> chess.Board:
    try:
        board = chess.Board(fen)
        if not board.is_valid():
            raise ValueError("Invalid chess position")
        return board
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from exc


def snapshot(board: chess.Board, ply: int, san: str | None = None, uci: str | None = None):
    return {"fen": board.fen(), "ply": ply, "san": san, "uci": uci}


def apply_line(board: chess.Board, moves: list[chess.Move]):
    positions = [snapshot(board, 0)]
    for index, move in enumerate(moves, 1):
        if move not in board.legal_moves:
            raise HTTPException(422, detail=f"Illegal move at ply {index}: {move.uci()}")
        san = board.san(move)
        board.push(move)
        positions.append(snapshot(board, index, san, move.uci()))
    return positions


@router.post("/load")
def load(request: LoadRequest):
    if request.pgn is not None and request.fen is not None:
        raise HTTPException(422, detail="Provide PGN or FEN, one at a time")
    if request.pgn is not None:
        stream = io.StringIO(request.pgn)
        try:
            game = chess.pgn.read_game(stream)
            if game is None or game.errors:
                raise ValueError("Invalid PGN")
            if chess.pgn.read_game(stream) is not None:
                raise ValueError("Load one PGN game at a time")
            board = game.board()
            if not board.is_valid() or board.chess960:
                raise ValueError("Unsupported or invalid starting position")
            moves = list(game.mainline_moves())
            if len(moves) > 1000:
                raise ValueError("PGN exceeds 1000 plies")
            return {"positions": apply_line(board, moves), "headers": dict(game.headers)}
        except ValueError as exc:
            raise HTTPException(422, detail=str(exc)) from exc
    board = board_from_fen(request.fen or chess.STARTING_FEN)
    return {"positions": [snapshot(board, 0)], "headers": {}}


@router.post("/position")
def position(request: PositionRequest):
    board = board_from_fen(request.fen)
    return {
        "fen": board.fen(),
        "turn": "white" if board.turn else "black",
        "legal": [{"uci": move.uci(), "san": board.san(move)} for move in board.legal_moves],
        "check": board.is_check(),
        "checkmate": board.is_checkmate(),
        "outcome": board.outcome().result() if board.outcome() else None,
    }


@router.post("/line")
def line(request: LineRequest):
    board = board_from_fen(request.fen)
    try:
        moves = [chess.Move.from_uci(move) for move in request.moves]
    except ValueError as exc:
        raise HTTPException(422, detail="Invalid UCI move") from exc
    return {"positions": apply_line(board, moves)}


@router.post("/analyse")
def analyse(request: AnalysisRequest):
    board = board_from_fen(request.fen)
    if board.is_game_over():
        return {"lines": [], "engine": None}
    if not engine_slot.acquire(blocking=False):
        raise HTTPException(503, detail="Stockfish is busy. Try again shortly.")
    try:
        path = os.environ.get("STOCKFISH_PATH", "/usr/games/stockfish")
        with chess.engine.SimpleEngine.popen_uci(path, timeout=10) as engine:
            engine.configure({"Threads": 1, "Hash": 64})
            results = engine.analyse(board, chess.engine.Limit(time=request.seconds), multipv=request.multipv)
            name = engine.id.get("name", "Stockfish")
        lines = []
        for info in results:
            score = info["score"].white()
            pv_board = board.copy()
            san = []
            uci = []
            for move in info.get("pv", [])[:40]:
                if move not in pv_board.legal_moves:
                    break
                san.append(pv_board.san(move))
                uci.append(move.uci())
                pv_board.push(move)
            lines.append({
                "cp": score.score(), "mate": score.mate(),
                "depth": info.get("depth"), "san": san, "uci": uci,
            })
        return {"engine": name, "lines": lines}
    except (OSError, chess.engine.EngineError, TimeoutError) as exc:
        raise HTTPException(503, detail="Stockfish analysis failed") from exc
    finally:
        engine_slot.release()


@router.post("/analyse-stream")
def analyse_stream(request: StreamRequest):
    board = board_from_fen(request.fen)

    def events():
        def event(data):
            return json.dumps(data) + chr(10)

        if board.is_game_over():
            yield event({"type": "done", "lines": []})
            return
        if not engine_slot.acquire(blocking=False):
            yield event({"type": "busy"})
            return
        try:
            path = os.environ.get("STOCKFISH_PATH", "/usr/games/stockfish")
            with chess.engine.SimpleEngine.popen_uci(path, timeout=10) as engine:
                engine.configure({"Threads": 1, "Hash": 64})
                count = min(3, board.legal_moves.count())
                stream = engine.analysis(board, chess.engine.Limit(depth=request.max_depth, time=30), multipv=count)
                by_depth = {}
                last_depth = 0
                heartbeat = time.monotonic()
                try:
                    while True:
                        if stream.would_block():
                            if time.monotonic() - heartbeat > 0.5:
                                yield event({"type": "heartbeat"})
                                heartbeat = time.monotonic()
                            time.sleep(0.03)
                            continue
                        try:
                            info = stream.next()
                        except (StopIteration,):
                            break
                        if info is None:
                            break
                        depth = info.get("depth", 0)
                        rank = info.get("multipv", 1)
                        if depth < 10 or "score" not in info or not info.get("pv") or rank > count:
                            continue
                        score = info["score"].white()
                        cursor = board.copy()
                        san, uci = [], []
                        for move in info["pv"][:40]:
                            if move not in cursor.legal_moves:
                                break
                            san.append(cursor.san(move))
                            uci.append(move.uci())
                            cursor.push(move)
                        by_depth.setdefault(depth, {})[rank] = {
                            "cp": score.score(), "mate": score.mate(), "depth": depth,
                            "san": san, "uci": uci,
                        }
                        if len(by_depth[depth]) == count and depth > last_depth:
                            last_depth = depth
                            yield event({"type": "update", "depth": depth,
                                         "engine": engine.id.get("name", "Stockfish"),
                                         "lines": [by_depth[depth][i] for i in range(1, count + 1)]})
                            by_depth = {d: v for d, v in by_depth.items() if d >= depth}
                finally:
                    stream.stop()
                    stream.wait()
                yield event({"type": "done", "depth": last_depth})
        except (OSError, chess.engine.EngineError, TimeoutError):
            yield event({"type": "error", "message": "Stockfish analysis failed"})
        finally:
            engine_slot.release()

    return StreamingResponse(events(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
