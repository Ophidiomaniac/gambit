"""Report study-line consolidation without changing authored content."""
from collections import Counter
import chess
from ml.curriculum.content import CONTENT
from ml.curriculum.study_layout import layout, position_key, SLOTS


def report():
    rows, totals = [], Counter()
    for kind, lessons in CONTENT["study_examples"].items():
        for ident, cases in lessons.items():
            groups, stages, hidden = layout(kind, ident)
            edges, positions, raw_moves, raw_positions = set(), set(), 0, 0
            for case in cases:
                board = chess.Board(case["fen"])
                positions.add(position_key(board))
                raw_positions += 1
                for uci in case["moves"]:
                    edges.add((position_key(board), uci))
                    board.push_uci(uci)
                    positions.add(position_key(board))
                    raw_moves += 1
                    raw_positions += 1
            row = {"kind": kind, "lesson": ident, "cases": len(cases),
                   "groups": len(groups), "case_groups": groups, "old_stages": len(SLOTS[kind]),
                   "new_stages": len(stages), "positions": len(positions),
                   "moves": len(edges), "duplicate_moves": raw_moves-len(edges),
                   "duplicate_positions": raw_positions-len(positions)}
            rows.append(row)
            totals.update({k: v for k, v in row.items() if isinstance(v, int)})
    return rows, totals


def markdown():
    rows, t = report()
    lines = ["# Study repetition audit", "",
             "This report covers the shared study reader for openings, endgames and concept lessons.",
             "The original cases and authored notes remain in `content.json`. Groups retain the longest",
             "line when another is a subset, or when lines share their start and finish. Distinct branches",
             "remain available. Identical position/move pairs are shown once per lesson.", "",
             f"- Lessons reviewed: {len(rows)}",
             f"- Original study cases: {t['cases']}",
             f"- Retained study groups: {t['groups']}",
             f"- Study stage slots: {t['old_stages']} before, {t['new_stages']} after",
             f"- Unique positions: {t['positions']}",
             f"- Duplicate position occurrences: {t['duplicate_positions']}",
             f"- Duplicate move occurrences removed: {t['duplicate_moves']}", "",
             "Practice, challenges, videos, specialist masterclasses and common-pattern courses retain",
             "their own workflows. Stage IDs remain stable for saved progress.", "",
             "| Type | Lesson | Cases | Groups | Study stages before → after | Unique positions | Repeated moves removed | Original cases grouped (longest first) |",
             "|---|---|---:|---:|---:|---:|---:|"]
    for r in rows:
        lines.append(f"| {r['kind']} | {r['lesson']} | {r['cases']} | {r['groups']} | "
                     f"{r['old_stages']} → {r['new_stages']} | {r['positions']} | {r['duplicate_moves']} | " + "; ".join(",".join(str(i+1) for i in group) for group in r["case_groups"]) + " |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    print(markdown(), end="")
