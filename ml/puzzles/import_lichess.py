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


def normalise(row, *, annotate=True):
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
    if annotate:
        tag_list = puzzle_themes(board.fen(), solution, tag_list)
    return {"fingerprint": fingerprint, "fen": board.fen(), "last_uci": last,
        "solution": solution, "themes": tag_list, "rating": rating, "source": "lichess",
        "source_id": pid, "rating_deviation": deviation, "popularity": popularity,
        "plays": plays, "game_url": url[:256]}


def category(row, item):
    themes = set(row[7].split()) if len(row) > 7 else {theme.lower() for theme in item["themes"]}
    for theme, name in (("mateIn1", "mate1"), ("mateIn2", "mate2"),
                        ("mateIn3", "mate3")):
        if theme in themes:
            return name
    if themes & {"materialGain", "trade", "sacrifice", "hangingPiece", "capturingDefender",
                 "advantage", "equality"}:
        return "material"
    return "general"


def import_sample(limit=2000, scan_limit=0):
    categories = {"mate1": .20, "mate2": .15, "mate3": .10, "material": .25, "general": .30}
    counts = {name: int(limit * share) for name, share in categories.items()}
    for name in list(categories)[:limit - sum(counts.values())]:
        counts[name] += 1
    quotas = counts
    buckets = {name: [] for name in categories}
    seen = {name: 0 for name in categories}
    from random import Random
    rng = Random(20261225)
    with Session(engine()) as db:
        existing_fingerprints = set(db.scalars(select(Puzzle.fingerprint)))
    selected_fingerprints = set()
    target_scan = max(1000000, limit * 1000)
    with urllib.request.urlopen(URL, timeout=90) as compressed:
        stream = zstandard.ZstdDecompressor().stream_reader(compressed, read_size=1<<20)
        text = io.TextIOWrapper(stream, encoding="utf-8", newline="")
        for n, row in enumerate(csv.reader(text)):
            if scan_limit and n >= scan_limit: break
            if n and n % 250000 == 0:
                print(f"Scanned {n:,}; selected {sum(len(group) for group in buckets.values())}", flush=True)
            item = normalise(row, annotate=False)
            if item is None or item["fingerprint"] in existing_fingerprints: continue
            group = category(row, item)
            group_bucket = buckets[group]
            q = quotas[group]
            if not q or item["fingerprint"] in selected_fingerprints: continue
            seen[group] += 1
            if len(group_bucket) < q:
                group_bucket.append(item)
                selected_fingerprints.add(item["fingerprint"])
            else:
                pick = rng.randrange(seen[group])
                if pick < q:
                    selected_fingerprints.discard(group_bucket[pick]["fingerprint"])
                    group_bucket[pick] = item
                    selected_fingerprints.add(item["fingerprint"])
            full = all(len(buckets[name]) == quotas[name] for name in categories)
            if full and n >= target_scan:
                break
    selected = [p for group in categories for p in buckets[group]]
    if len(selected) < limit:
        short = {name: quotas[name] - len(buckets[name]) for name in categories if quotas[name] > len(buckets[name])}
        raise RuntimeError(f"Only found {len(selected)} unique puzzles after filtering ({short}). No rows were imported.")
    selected = selected[:limit]
    for item in selected:
        item["themes"] = puzzle_themes(item["fen"], item["solution"], item["themes"])
    with Session(engine()) as db:
        rows = [Puzzle(**p) for p in selected]
        db.add_all(rows)
        db.commit()
        print(f"Imported {len(rows)} new Lichess puzzles; requested {limit}.", flush=True)
        print("Rating range:", min(p["rating"] for p in selected), "-", max(p["rating"] for p in selected), flush=True)
        print("Theme count:", len({theme for p in selected for theme in p["themes"]}), flush=True)
        print("Theme groups:", {name: counts[name] for name in categories}, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=2000)
    parser.add_argument("--scan-limit", type=int, default=0, help="Limit rows for a quick test; zero scans full export")
    args = parser.parse_args()
    if not 1 <= args.limit <= 2000: parser.error("--limit must be between 1 and 2000")
    import_sample(args.limit, args.scan_limit)
