from collections import Counter

import chess

from sqlalchemy import select

from app.models import AccountGame, Activity, AnalyzedMove, Game, GameAnalysis
from app.study_models import RatingEvent
from ml.coaching.learner import owner_colour, ERRORS
from ml.coaching.tactics import phase
from ml.coaching import ratings as rating_service
from app.classification import ACCURATE_LABELS


def report(db):
    from ml.coaching import training, retention
    available = set()
    run_keys = {}
    rating_service.ensure_games(db)
    ratings = {"chesscom": [], "gambit": [], "coach_practice": [], "general_puzzle": [], "notation": []}
    rows = db.execute(select(Game, AccountGame).join(AccountGame, AccountGame.game_id == Game.id)
                      .where(Game.source == "chesscom").order_by(Game.played_at)).all()
    for game, link in rows:
        value = game.white_rating if link.colour == "white" else game.black_rating
        if value:
            ratings["chesscom"].append({"date": game.played_at.isoformat(), "rating": value})
    for event in db.scalars(select(RatingEvent).order_by(RatingEvent.created_at, RatingEvent.id)):
        if event.kind in ratings:
            ratings[event.kind].append({"date": event.created_at.isoformat(), "rating": event.rating})
    archives = retention.load_archives(db)
    game_keys = set(db.scalars(select(Game.source_key)))
    from sqlalchemy import and_, or_, exists
    previous_moves = exists().where(AnalyzedMove.analysis_id == GameAnalysis.id)
    report_runs = list(db.execute(select(GameAnalysis, Game).join(Game, Game.id == GameAnalysis.game_id)
        .where(or_(GameAnalysis.status == "complete",
                   and_(GameAnalysis.status.in_(("pending", "running")), previous_moves)))
        .order_by(GameAnalysis.finished_at.desc())))
    reviewed_keys = {game.source_key for _, game in report_runs}
    for a in archives:
        if a.get("source_key") not in game_keys and a.get("chesscom_rating"):
            ratings["chesscom"].append({"date": a["played_at"], "rating": a["chesscom_rating"]})
    ratings["chesscom"].sort(key=lambda p: p["date"])
    if not ratings["gambit"] and ratings["chesscom"]:
        ratings["gambit"].append(dict(ratings["chesscom"][-1]))
    from ml.coaching.summaries import summarize
    from ml.coaching.opening_stats import family
    counts, by_player = Counter(), {"white": Counter(), "black": Counter()}
    retained_labels, retained_traits = Counter(), Counter()
    from ml.tactics.traits import stored_traits
    recent, phases, openings = [], {}, {}
    move_class_history = []
    opening_report = {"white": {}, "black": {}}
    analyzed_games = 0
    incomplete_themes = 0

    def add_summary(summary, colour, played_at):
        nonlocal analyzed_games
        for side, labels in summary.get("labels", {}).items():
            by_player[side].update(labels)
            if side == colour:
                counts.update(labels)
                retained_labels.update(labels)
        if colour in ("white", "black"):
            if played_at:
                move_class_history.append({"date": played_at, "labels": summary.get("labels", {}).get(colour, {})})
            analyzed_games += 1
            retained_traits.update(summary.get("traits", {}))
            for name, values in summary.get("phases", {}).items():
                bucket = phases.setdefault(name, {"moves": 0, "errors": 0, "correct": 0})
                bucket["moves"] += values["moves"]
                bucket["errors"] += values["errors"]
                # Older archives have only error counts, so their phase
                # accuracy remains an estimate until reanalyzed.
                bucket["correct"] += values.get("correct", values["moves"] - values["errors"])


    def add_opening(name, main, colour, outcome):
        if colour not in ("white", "black"):
            return
        def increment(bucket):
            bucket["games"] += 1
            if outcome in ("win", "loss", "draw"):
                bucket[{"win": "wins", "loss": "losses", "draw": "draws"}[outcome]] += 1
        if name:
            increment(openings.setdefault(name, {"games": 0, "wins": 0, "losses": 0, "draws": 0}))
        if main:
            increment(opening_report[colour].setdefault(main, {"games": 0, "wins": 0, "losses": 0, "draws": 0}))

    for run, game in report_runs:
        run_keys[run.id] = game.source_key
        colour = owner_colour(db, game)
        moves = list(db.scalars(select(AnalyzedMove).where(AnalyzedMove.analysis_id == run.id)))
        available.update((run.id, move.ply) for move in moves if move.colour == colour and training.eligible(move))
        add_summary(summarize(moves, colour), colour, game.played_at.isoformat())
        link = db.scalar(select(AccountGame).where(AccountGame.game_id == game.id,
                                                  AccountGame.colour == colour).limit(1)) if colour else None
        outcome = game.owner_outcome or (link.outcome if link else None)
        add_opening(game.opening, family(game.opening, game.pgn), colour, outcome)
        own_rating = (game.white_rating if colour == "white" else game.black_rating) if colour else None
        opponent_rating = (game.black_rating if colour == "white" else game.white_rating) if colour else None
        estimate = None
        if colour and not own_rating:
            estimate = db.scalar(select(RatingEvent).where(RatingEvent.event_key == f"gambit-game:{game.id}"))
        recent.append({"game_id": game.id, "analysis_id": run.id, "white": game.white, "black": game.black,
                       "colour": colour, "outcome": outcome, "your_rating": own_rating or (estimate.rating if estimate else 0),
                       "rating_estimated": bool(estimate and not own_rating),
                       "opponent_rating": opponent_rating or 0, "finished_at": run.finished_at})
    for a in archives:
        if a.get("source_key") in reviewed_keys:
            continue
        add_summary(a, a.get("colour"), a.get("played_at"))
        if not a.get("traits_complete", False):
            incomplete_themes += 1
        add_opening(a.get("opening"), a.get("opening_family"), a.get("colour"), a.get("outcome"))
    for side in opening_report:
        opening_report[side] = [{"name": name, **values} for name, values in
            sorted(opening_report[side].items(), key=lambda pair: (-pair[1]["games"], pair[0]))]
    game_results = []
    links = {}
    for link in db.scalars(select(AccountGame)):
        links.setdefault(link.game_id, []).append(link)
    for game in db.scalars(select(Game)):
        if game.source == "bot" and game.owner_outcome == "playing":
            continue
        attached = links.get(game.id, [])
        colour = game.owner_colour or (attached[0].colour if attached else None)
        if colour:
            outcome = game.owner_outcome or next((l.outcome for l in attached if l.colour == colour), None)
            opponent = game.black_rating if colour == "white" else game.white_rating
            game_results.append({"date": game.played_at.isoformat(), "outcome": outcome, "source": game.source,
                                 "opponent_rating": opponent})
    game_results.extend({"date": a["played_at"], "outcome": a.get("outcome"), "source": a.get("source", "pgn"), "opponent_rating": a.get("opponent_rating")} for a in archives
                        if a.get("colour") and a.get("source_key") not in game_keys)
    practice_events = list(db.scalars(select(Activity).where(Activity.kind.in_(training.PRACTICE_EVENT_KINDS))))
    attempts = [event for event in practice_events if event.kind == "coach_practice"]
    correct = sum(bool(a.details.get("correct")) for a in attempts)
    solved = training.solved_positions(practice_events)
    # A position belongs to the game and ply even when a review gets a new ID.
    historical, legacy = {}, {}
    for archive in archives:
        plies, unknown = retention.archived_plies(archive)
        key = archive.get("source_key")
        historical[key] = plies
        legacy[key] = unknown
    live_positions = {}
    live_solved = {}
    for run_id, ply in available:
        key = run_keys[run_id]
        live_positions.setdefault(key, set()).add(ply)
        if (run_id, ply) in solved:
            live_solved.setdefault(key, set()).add(ply)
    puzzle_keys = set(historical) | set(live_positions)
    game_puzzle_total = solved_count = 0
    for key in puzzle_keys:
        previous = historical.get(key, set())
        current = live_positions.get(key, set())
        completed = previous | live_solved.get(key, set())
        game_puzzle_total += max(len(previous | current), legacy.get(key, 0))
        solved_count += max(len(completed), legacy.get(key, 0))
    puzzle_remaining = max(0, game_puzzle_total - solved_count)
    other_kinds = {"general_puzzles": "general_puzzle_solved", "opening_lessons": "opening_lesson_completed",
                   "opening_challenges": "opening_challenge_completed", "endgame_lessons": "endgame_lesson_completed",
                   "endgame_challenges": "endgame_challenge_completed"}
    other = {key: sum(db.scalars(select(Activity.count).where(Activity.kind == kind))) for key, kind in other_kinds.items()}
    learned = list(db.scalars(select(Activity).where(Activity.kind == "learning_lesson_completed")))
    for category in ("gambits", "traps", "midgame", "calculation", "defense", "structures"):
        other[category + "_lessons"] = sum(event.count for event in learned if event.details.get("category") == category)
    from ml.openings.course import COURSE
    from ml.openings.extra import GAMBIT_PARENTS
    from ml.endgames.course import COURSES
    from ml.learning.catalog import LESSONS, CATEGORIES
    from app.puzzle_models import Puzzle, PuzzleAttempt
    from sqlalchemy import func
    from ml.curriculum.stage_progress import stage_progress
    lesson_stages = stage_progress(db)
    lesson_totals = {"opening_lessons": len(COURSE), "endgame_lessons": len(COURSES)}
    lesson_totals.update({c + "_lessons": sum(l.category == c for l in LESSONS) for c in CATEGORIES})
    from ml.patterns.catalog import PATTERNS
    lesson_totals["patterns_lessons"] = len(PATTERNS)
    other["patterns_lessons"] = sum(r.count for r in db.scalars(select(Activity).where(Activity.kind == "pattern_completed")))
    lesson_totals["opening_lessons"] -= len(GAMBIT_PARENTS)
    lesson_totals["gambits_lessons"] += len(GAMBIT_PARENTS)
    puzzle_total = db.scalar(select(func.count(Puzzle.id)).where(Puzzle.active.is_(True))) or 0
    puzzle_solved = db.scalar(select(func.count(func.distinct(PuzzleAttempt.puzzle_id)))
                             .join(Puzzle, Puzzle.id == PuzzleAttempt.puzzle_id)
                             .where(Puzzle.active.is_(True), PuzzleAttempt.status == "solved")) or 0
    from ml.notation.progress import inventory as notation_inventory
    return {"notation_progress": notation_inventory(db), "game_results": game_results, "phases": phases, "openings": dict(sorted(openings.items(), key=lambda item: -item[1]["games"])[:10]),
            "opening_report": opening_report, "analyzed_games": analyzed_games,
            "overall_accuracy": round(100 * sum(counts[label] for label in counts if label.lower() in ACCURATE_LABELS) /
                                      max(1, sum(counts.values())), 1),
            "incomplete_theme_games": incomplete_themes,
            "ratings": ratings, "move_class_history": move_class_history, "retained_labels": dict(retained_labels), "retained_traits": dict(retained_traits),
            "retained_moves": sum(retained_labels.values()), "owner_labels": dict(counts), "player_labels": {k: dict(v) for k, v in by_player.items()},
            "recent_games": recent[:20], "practice": {"attempts": len(attempts), "correct": correct},
            "training_progress": {"game_puzzles": {"total": game_puzzle_total, "solved": solved_count,
                                                    "remaining": puzzle_remaining},
                                  "lesson_totals": lesson_totals, "lesson_stages": lesson_stages,
                                  "general_puzzle_bank": {"solved": puzzle_solved, "total": puzzle_total}, **other},
            "rating_note": """Ratings are provisional estimates. Gambit combines analyzed move quality and practice, starting from Chess.com or 1200."""}
