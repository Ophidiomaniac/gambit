"""Stockfish-backed candidate lines for the authored pattern studies."""
import hashlib
import chess
import chess.engine
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.models import Activity
from ml.endgames import engine

REVISION = "patterns-sf13-v2"
VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 20}


def board_for(pattern, side=None):
    board = chess.Board(pattern.setup) if "/" in pattern.setup else chess.Board()
    if "/" not in pattern.setup:
        for san in pattern.setup.split():
            board.push_san(san)
    if side is not None:
        board.turn = side
        board.ep_square = None
        board.clear_stack()
    return board


def cache_key(pattern):
    return "pattern-lines:" + hashlib.sha256((REVISION + repr(pattern)).encode()).hexdigest()[:40]


def risk_candidates(board, excluded):
    side = board.turn
    candidates = []
    for move in board.legal_moves:
        if move in excluded:
            continue
        piece = board.piece_at(move.from_square)
        capture = board.piece_at(move.to_square)
        after = board.copy()
        after.push(move)
        attacked = after.is_attacked_by(not side, move.to_square)
        defended = after.is_attacked_by(side, move.to_square)
        score = (VALUES[piece.piece_type] if attacked and not defended else 0) * 4
        score += 3 if piece.piece_type == chess.KING and not board.is_castling(move) else 0
        score -= VALUES[capture.piece_type] * 3 if capture else 0
        score -= 4 if after.is_check() else 0
        candidates.append((score, move.uci(), move))
    return [m for _, _, m in sorted(candidates, reverse=True)[:3]]


def serialize(board, info):
    copy = board.copy()
    moves = []
    for move in info.get("pv", [])[:6]:
        if move not in copy.legal_moves:
            break
        moves.append(move.uci())
        copy.push(move)
    return {"moves": moves, "score": info["score"].pov(board.turn).score(mate_score=10000)}


def calculate(pattern, sf):
    output = {}
    for side, name in ((chess.WHITE, "white"), (chess.BLACK, "black")):
        board = board_for(pattern, side)
        top = sf.analyse(board, chess.engine.Limit(depth=13), multipv=3)
        lines = [serialize(board, i) for i in top if i.get("pv")]
        excluded = {chess.Move.from_uci(l["moves"][0]) for l in lines}
        risks = []
        for move in risk_candidates(board, excluded):
            info = sf.analyse(board, chess.engine.Limit(depth=12), root_moves=[move])
            if info.get("pv"):
                risks.append(serialize(board, info))
        risky = min(risks, key=lambda r: r["score"]) if risks else None
        output[name] = {"options": lines, "risk": risky}
    return output


def stored(db, pattern):
    row = db.scalar(select(Activity).where(Activity.event_key == cache_key(pattern)))
    return row.details if row else None


def save(bind, pattern, result):
    with Session(bind) as db:
        if stored(db, pattern):
            return
        db.add(Activity(event_key=cache_key(pattern), kind="pattern_engine_cache", count=1, details=result))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()


def generate(bind, pattern):
    with Session(bind) as db:
        if stored(db, pattern):
            return
    with engine.session() as sf:
        result = calculate(pattern, sf)
    save(bind, pattern, result)
