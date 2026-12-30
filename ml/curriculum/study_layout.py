"""Group overlapping study lines while retaining stable course stage IDs."""
from functools import lru_cache
import chess
from ml.curriculum.content import CONTENT

# Existing stage IDs remain stable for saved progress.
SLOTS = {
    "opening": {0: [0], 1: [3], 2: [1], 4: [2, 5], 7: [4]},
    "endgame": {0: [0], 1: [1], 2: [2], 3: [3, 5], 4: [4]},
    "concept": {i: [i] for i in range(6)},
}


def position_key(board):
    # Ignore move clocks, retain side, castling and legal en-passant rights.
    return " ".join(board.fen(en_passant="legal").split()[:4])


@lru_cache(maxsize=256)
def layout(kind, lesson_id):
    cases = CONTENT.get("study_examples", {}).get(kind, {}).get(lesson_id)
    if cases is None:
        return None
    slots = SLOTS[kind]
    order = [i for indices in slots.values() for i in indices if i < len(cases)]
    states, endpoints, case_edges = [], [], []
    for case in cases:
        board = chess.Board(case["fen"])
        root = position_key(board)
        keys, moves = {root}, set()
        for uci in case["moves"]:
            moves.add((position_key(board), uci))
            board.push_uci(uci)
            keys.add(position_key(board))
        states.append(keys)
        case_edges.append(moves)
        endpoints.append((root, position_key(board)))
    rank = {i: n for n, i in enumerate(order)}
    # Keep the longest line when another case is a suffix, prefix or subset.
    # A shared position alone does not make two different branches redundant.
    components = []
    for i in sorted(order, key=lambda i: (-len(cases[i]["moves"]), rank[i])):
        match = next((g for g in components if states[i] <= g[1]
                      or endpoints[i] == g[2]), None)
        if match:
            match[0].append(i)
            match[1].update(states[i])
        else:
            components.append(([i], set(states[i]), endpoints[i]))
    groups = sorted((members for members, _, _ in components),
                    key=lambda members: min(rank[i] for i in members))
    # A line can also be fully covered by several earlier branches. Attach
    # its notes to the closest existing group instead of creating an empty stage.
    retained, covered = [], set()
    for group in groups:
        moves = set().union(*(case_edges[i] for i in group))
        if retained and moves <= covered:
            closest = max(retained, key=lambda g: len(moves & set().union(*(case_edges[i] for i in g))))
            closest.extend(group)
            closest.sort(key=lambda i: (-len(cases[i]["moves"]), rank[i]))
        else:
            retained.append(group)
            covered.update(moves)
    groups = retained
    owner = {i: n for n, members in enumerate(groups) for i in members}
    stage_chapters = {}
    assigned = set()
    for stage, indices in slots.items():
        chapters = []
        for i in indices:
            group = owner.get(i)
            if group is not None and group not in assigned:
                chapters.append(group)
                assigned.add(group)
        if chapters:
            stage_chapters[stage] = chapters
    return tuple(tuple(g) for g in groups), stage_chapters, tuple(s for s in slots if s not in stage_chapters)


def navigation(kind, lesson_id):
    plan = layout(kind, lesson_id)
    if plan is None:
        return {}
    return {"study_chapters": plan[1], "hidden_stages": list(plan[2])}


def next_stage(kind, lesson_id, stage, total):
    plan = layout(kind, lesson_id)
    hidden = plan[2] if plan else ()
    return next((i for i in range(stage, total) if i not in hidden), total - 1)


def active_stages(kind, lesson_id, total):
    plan = layout(kind, lesson_id)
    return [i for i in range(total) if not plan or i not in plan[2]]


def display_stages(kind, lesson_id, stages):
    plan = layout(kind, lesson_id)
    result = list(stages)
    if plan:
        for number, stage in enumerate(plan[1], 1):
            result[stage] = f"Study {number} · " + ("Position and plan" if number == 1 else "Other continuations")
    return result
