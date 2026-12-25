"""Stream a diverse, quality-filtered sample from Lichess's CC0 puzzle export.

Compressed data is processed as a stream and is never written to the repository or disk.
"""
import argparse
import csv
import hashlib
import io
import urllib.request
import chess
import zstandard
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import engine
from app.puzzle_models import Puzzle
from ml.puzzles.themes import puzzle_themes

URL = "https://database.lichess.org/lichess_db_puzzle.csv.zst"


def friendly(theme):
    aliases = {"mateIn1":"Mate in one", "mateIn2":"Mate in two", "mateIn3":"Mate in three",
        "mateIn4":"Mate in four", "mateIn5":"Mate in five or more", "veryLong":"Very long",
        "long":"Long", "short":"Short", "oneMove":"One move", "kingsideAttack":"Kingside attack",
        "queensideAttack":"Queenside attack", "hangingPiece":"Hanging piece",
        "capturingDefender":"Capturing the defender", "defensiveMove":"Defensive move",
        "quietMove":"Quiet move", "promotion":"Promotion", "underPromotion":"Underpromotion"}
    if theme in aliases: return aliases[theme]
    word = "".join(" " + c.lower() if c.isupper() else c for c in theme).strip()
    return word.capitalize()


def normalise(row):
    if len(row) < 10: return None
    pid, fen, moves, rating, deviation, popularity, plays, themes, url, _opening = row[:10]
    try:
        rating, deviation, popularity, plays = map(int, (rating, deviation, popularity, plays))
        board = chess.Board(fen)
    except (ValueError, TypeError): return None
    if not board.is_valid() or not moves or rating < 600 or rating > 2600: return None
    if deviation > 100 or popularity < 80 or plays < 50: return None
    line = moves.split()
    # Lichess FEN is one opponent move before the puzzle starts.
    try:
        first = chess.Move.from_uci(line[0])
        if first not in board.legal_moves: return None
        board.push(first)
        solution, check = line[1:], board.copy(stack=False)
        if not solution: return None
        for raw in solution:
            move = chess.Move.from_uci(raw)
            if move not in check.legal_moves: return None
            check.push(move)
    except (ValueError, IndexError): return None
    last = first.uci()
    fingerprint = hashlib.sha256(" ".join(board.fen().split()[:4]).encode()).hexdigest()
    tag_list = [friendly(t) for t in themes.split()]
    tag_list = puzzle_themes(board.fen(), solution, tag_list)
    return {"fingerprint": fingerprint, "fen": board.fen(), "last_uci": last,
        "solution": solution, "themes": tag_list, "rating": rating, "source": "lichess",
        "source_id": pid, "rating_deviation": deviation, "popularity": popularity,
        "plays": plays, "game_url": url[:256]}


def import_sample(limit=1500, scan_limit=0):
    quotas = [limit // 9 + int(i < limit % 9) for i in range(9)]
    buckets = [[] for _ in quotas]
    seen = [0] * len(quotas)
    target_scan = max(500000, limit * 800)
    with urllib.request.urlopen(URL, timeout=90) as compressed:
        stream = zstandard.ZstdDecompressor().stream_reader(compressed, read_size=1<<20)
        text = io.TextIOWrapper(stream, encoding="utf-8", newline="")
        for n, row in enumerate(csv.reader(text)):
            if scan_limit and n >= scan_limit: break
            if n >= target_scan and all(len(buckets[i]) >= quotas[i] for i in range(9)): break
            item = normalise(row)
            if item is None: continue
            bucket = min(8, (item["rating"] - 600) // 250)
            seen[bucket] += 1
            q = quotas[bucket]
            if len(buckets[bucket]) < q:
                buckets[bucket].append(item)
            else:
                import random
                pick = random.randrange(seen[bucket])
                if pick < q: buckets[bucket][pick] = item
            if n and n % 250000 == 0:
                print(f"Scanned {n:,}; selected {sum(map(len,buckets))}", flush=True)
            if all(len(buckets[i]) == quotas[i] for i in range(9)) and scan_limit and n >= scan_limit:
                break
    selected = [p for group in buckets for p in group]
    if not selected: raise RuntimeError("No suitable puzzles found in the streamed sample.")
    with Session(engine()) as db:
        existing = set(db.scalars(select(Puzzle.fingerprint).where(
            Puzzle.fingerprint.in_([p["fingerprint"] for p in selected]))))
        rows = [Puzzle(**p) for p in selected if p["fingerprint"] not in existing]
        db.add_all(rows)
        db.commit()
        print(f"Imported {len(rows)} Lichess puzzles ({len(existing)} duplicates skipped); requested {limit}.", flush=True)
        print("Rating range:", min(p["rating"] for p in selected), "-", max(p["rating"] for p in selected), flush=True)
        print("Theme count:", len({theme for p in selected for theme in p["themes"]}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=1500)
    parser.add_argument("--scan-limit", type=int, default=0, help="Limit rows for a quick test; zero scans full export")
    args = parser.parse_args()
    if not 1 <= args.limit <= 1500: parser.error("--limit must be between 1 and 1500")
    import_sample(args.limit, args.scan_limit)
