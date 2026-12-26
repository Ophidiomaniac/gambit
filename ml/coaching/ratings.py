"""Provisional ratings. Event replay keeps reanalysis from counting a game twice."""
from sqlalchemy import select

from app.models import AccountGame, AnalyzedMove, Game
from app.study_models import RatingEvent
from ml.coaching.learner import owner_colour

QUALITY = {"brilliant": 1, "great": .99, "best": .97, "excellent": .93, "book": .93,
           "good": .78, "tricky": .65, "inaccuracy": .55, "mistake": .30, "miss": .25, "blunder": .10}


def chess_rating(db):
    rows = db.execute(select(Game, AccountGame).join(AccountGame, AccountGame.game_id == Game.id)
                      .where(Game.source == "chesscom").order_by(Game.played_at.desc())).all()
    from app.models import Activity
    candidates = [(g.played_at.isoformat(), g.white_rating if l.colour == "white" else g.black_rating) for g, l in rows]
    game_keys = set(db.scalars(select(Game.source_key)))
    candidates.extend((a.details["played_at"], a.details.get("chesscom_rating")) for a in
                      db.scalars(select(Activity).where(Activity.kind == "archived_game"))
                      if a.details.get("source_key") not in game_keys)
    return next((rating for _, rating in sorted(candidates, key=lambda p: p[0], reverse=True) if rating), None)


def replay(db):
    db.flush()
    events = list(db.scalars(select(RatingEvent).where(RatingEvent.kind == "gambit")
                             .order_by(RatingEvent.created_at, RatingEvent.id)))
    current = None
    for event in events:
        data = event.details
        if "score" not in data:
            current = event.rating
            continue
        if current is None:
            current = data.get("anchor", 1200)
        opponent = data.get("opponent", data.get("anchor", 1200))
        expected = 1 / (1 + 10 ** ((opponent - current) / 400))
        current = max(100, min(3500, round(current + data.get("k", 24) * (data["score"] - expected))))
        event.rating = current


def gambit_event(db, key, score, opponent, k, details, occurred_at=None):
    event = db.scalar(select(RatingEvent).where(RatingEvent.event_key == key))
    data = {**details, "score": score, "opponent": opponent, "k": k, "anchor": chess_rating(db) or 1200,
            "provisional": True}
    if event:
        data["anchor"] = event.details.get("anchor", data["anchor"])
        event.details = {**event.details, **data}
    else:
        event = RatingEvent(event_key=key, kind="gambit", rating=data["anchor"], details=data)
        if occurred_at:
            event.created_at = occurred_at
        db.add(event)
    replay(db)


def game_event(db, run):
    game = db.get(Game, run.game_id)
    if game and game.source == "bot":
        from app.study_models import RatingEvent
        event = db.scalar(select(RatingEvent).where(RatingEvent.event_key == f"gambit-game:{game.id}"))
        if event and event.details.get("source") == "bot_play":
            return
    colour = owner_colour(db, game) if game else None
    if not colour:
        return
    moves = list(db.scalars(select(AnalyzedMove).where(AnalyzedMove.analysis_id == run.id,
                                                        AnalyzedMove.colour == colour)))
    scores = [QUALITY[m.label.lower()] for m in moves if m.label.lower() in QUALITY and not m.forced]
    if not scores:
        return
    opponent = game.black_rating if colour == "white" else game.white_rating
    gambit_event(db, f"gambit-game:{game.id}", sum(scores) / len(scores),
                 opponent or chess_rating(db) or 1200, 12,
                 {"game_id": game.id, "moves": len(scores), "source": "game_analysis"}, run.finished_at)


def ensure_games(db):
    from app.models import GameAnalysis
    changed = False
    runs = db.scalars(select(GameAnalysis).where(GameAnalysis.status == "complete")
                      .order_by(GameAnalysis.finished_at, GameAnalysis.id)).all()
    for run in runs:
        key = f"gambit-game:{run.game_id}"
        if not db.scalar(select(RatingEvent.id).where(RatingEvent.event_key == key)):
            game_event(db, run)
            changed = True
    if changed:
        replay(db)
        db.commit()
