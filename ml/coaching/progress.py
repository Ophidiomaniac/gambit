from collections import Counter

import chess

from sqlalchemy import select

from app.models import AccountGame, Activity, AnalyzedMove, Game, GameAnalysis
from app.study_models import RatingEvent
from ml.coaching.learner import owner_colour, ERRORS
from ml.coaching.tactics import phase
from ml.coaching import ratings as rating_service


def report(db):
    from ml.coaching import training, retention
    available = set()
    rating_service.ensure_games(db)
    ratings = {"chesscom": [], "gambit": [], "coach_practice": [], "general_puzzle": []}
    rows = db.execute(select(Game, AccountGame).join(AccountGame, AccountGame.game_id == Game.id)
                      .where(Game.source == "chesscom").order_by(Game.played_at)).all()
    for game, link in rows:
        value = game.white_rating if link.colour == "white" else game.black_rating
        if value:
            ratings["chesscom"].append({"date": game.played_at.isoformat(), "rating": value})
    for event in db.scalars(select(RatingEvent).order_by(RatingEvent.created_at, RatingEvent.id)):
        if event.kind in ratings:
            ratings[event.kind].append({"date": event.created_at.isoformat(), "rating": event.rating})
    archives = [a.details for a in db.scalars(select(Activity).where(Activity.kind == "archived_game"))]
    game_keys = set(db.scalars(select(Game.source_key)))
    reviewed_keys = set(db.scalars(select(Game.source_key).join(GameAnalysis, GameAnalysis.game_id == Game.id)
                                  .where(GameAnalysis.status == "complete")))
    for a in archives:
        if a.get("source_key") not in game_keys and a.get("chesscom_rating"):
            ratings["chesscom"].append({"date": a["played_at"], "rating": a["chesscom_rating"]})
    ratings["chesscom"].sort(key=lambda p: p["date"])
    if not ratings["gambit"] and ratings["chesscom"]:
        ratings["gambit"].append(dict(ratings["chesscom"][-1]))
    counts, by_player = Counter(), {"white": Counter(), "black": Counter()}
    retained_labels, retained_traits = Counter(), Counter()
    from ml.tactics.traits import stored_traits
    recent, phases, openings = [], {}, {}
    for run, game in db.execute(select(GameAnalysis, Game).join(Game, Game.id == GameAnalysis.game_id)
                                .where(GameAnalysis.status == "complete")
                                .order_by(GameAnalysis.finished_at.desc())):
        colour = owner_colour(db, game)
        labels = Counter()
        for move in db.scalars(select(AnalyzedMove).where(AnalyzedMove.analysis_id == run.id)):
            labels[move.label] += 1
            by_player[move.colour][move.label] += 1
            if move.colour == colour:
                retained_labels[move.label] += 1
                reply = (move.after_lines or [{}])[0].get("uci", [])
                retained_traits.update(stored_traits(move.fen_before, move.uci, " ".join(reply[:5])))
                if move.label.lower() in ERRORS and move.lines and move.lines[0].get("uci"):
                    try:
                        position = chess.Board(move.fen_before)
                        best = chess.Move.from_uci(move.lines[0]["uci"][0])
                        if best in position.legal_moves:
                            tactical = set(stored_traits(move.fen_before, best.uci(), " ".join(move.lines[0]["uci"][1:5])))
                            if tactical.intersection({"Fork", "Pin", "Skewer", "Discovered attack", "Sacrifice"}):
                                retained_traits["Missed tactic"] += 1
                    except (ValueError, IndexError):
                        pass
                if move.label.lower() in {"blunder", "mistake", "miss"}:
                    retained_traits["Material or positional error"] += 1
                if training.eligible(move):
                    available.add((run.id, move.ply))
                counts[move.label] += 1
                bucket = phases.setdefault(phase(chess.Board(move.fen_before)), {"moves": 0, "errors": 0})
                bucket["moves"] += 1
                bucket["errors"] += int(not move.forced and move.label.lower() in ERRORS)
        if colour and game.opening:
            opening = openings.setdefault(game.opening, {"games": 0, "wins": 0, "losses": 0, "draws": 0})
            opening["games"] += 1
            outcome = game.owner_outcome
            if not outcome:
                link = db.scalar(select(AccountGame).where(AccountGame.game_id == game.id,
                                                             AccountGame.colour == colour).limit(1))
                outcome = link.outcome if link else None
            if outcome in ("win", "loss", "draw"):
                opening[{"win": "wins", "loss": "losses", "draw": "draws"}[outcome]] += 1
        link = db.scalar(select(AccountGame).where(AccountGame.game_id == game.id,
                                                  AccountGame.colour == colour).limit(1)) if colour else None
        outcome = game.owner_outcome or (link.outcome if link else None)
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
        for name, values in a.get("phases", {}).items():
            bucket = phases.setdefault(name, {"moves": 0, "errors": 0})
            bucket["moves"] += values["moves"]
            bucket["errors"] += values["errors"]
        for side, labels in a.get("labels", {}).items():
            by_player[side].update(labels)
            if side == a.get("colour"):
                counts.update(labels)
        if a.get("colour") and a.get("opening"):
            opening = openings.setdefault(a["opening"], {"games": 0, "wins": 0, "losses": 0, "draws": 0})
            opening["games"] += 1
            if a.get("outcome") in ("win", "loss", "draw"):
                opening[{"win": "wins", "loss": "losses", "draw": "draws"}[a["outcome"]]] += 1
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
    archived_solved = sum(a.get("solved_puzzles", 0) for a in archives)
    solved_count = len(available & solved) + archived_solved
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
    lesson_totals["opening_lessons"] -= len(GAMBIT_PARENTS)
    lesson_totals["gambits_lessons"] += len(GAMBIT_PARENTS)
    puzzle_total = db.scalar(select(func.count(Puzzle.id)).where(Puzzle.active.is_(True))) or 0
    puzzle_solved = db.scalar(select(func.count(func.distinct(PuzzleAttempt.puzzle_id)))
                             .join(Puzzle, Puzzle.id == PuzzleAttempt.puzzle_id)
                             .where(Puzzle.active.is_(True), PuzzleAttempt.status == "solved")) or 0
    return {"game_results": game_results, "phases": phases, "openings": dict(sorted(openings.items(), key=lambda item: -item[1]["games"])[:10]),
            "ratings": ratings, "retained_labels": dict(retained_labels), "retained_traits": dict(retained_traits),
            "retained_moves": sum(retained_labels.values()), "owner_labels": dict(counts), "player_labels": {k: dict(v) for k, v in by_player.items()},
            "recent_games": recent[:20], "practice": {"attempts": len(attempts), "correct": correct},
            "training_progress": {"game_puzzles": {"total": len(available) + archived_solved, "solved": solved_count,
                                                    "remaining": len(available) - len(available & solved)},
                                  "lesson_totals": lesson_totals, "lesson_stages": lesson_stages,
                                  "general_puzzle_bank": {"solved": puzzle_solved, "total": puzzle_total}, **other},
            "rating_note": "Ratings are provisional estimates. "
                           "Gambit combines analyzed move quality and practice, starting from Chess.com or 1200."}
