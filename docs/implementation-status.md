# Gambit implementation status

## Available

* **Board analysis** — temporary legal play, FEN/PGN, Stockfish lines, evaluation,
  navigation and board editing.
* **Library and review** — Chess.com Rapid import, PGN and bot games, one saved
  review per game, classifications, evaluation graph, coach explanations and
  saved variations. Review retention keeps compact statistics when old reviews
  are removed.
* **Coach** — one-way explanations for reviewed and explored moves, personal
  game practice and Maia-predicted alternatives. The explanations can fall back
  to board-derived text when the local model is unavailable.
* **Learnings** — opening, endgame, gambit, trap, middlegame, calculation,
  defence and pawn-structure courses. Study chapters combine original notes,
  replayable positions, reflection questions and optional cached coach insights.
  Practice, challenges and mastery remain available in each course.
* **Play and puzzles** — Maia or limited-strength Stockfish opponents, saved bot
  games, rated general puzzles, hints, retries, calibration and theme statistics.
* **Profile** — rating history, game results, retained move statistics, training
  progress and an activity calendar. Mobile layout and LAN web-app access exist.
* **Syzygy** — verified 3–5 piece tables, local probing and Stockfish integration.
  Supported endgames show the tablebase result and candidate moves.

## Lesson pacing

Openings have ten main stages. Concept and endgame courses have nine, including
five focused study stages, guided work, practice, a challenge and review or
mastery. Stages are grouped into collapsible Learn, Practise and Apply, Master
or Review sections. Progress from the earlier five-stage courses is migrated.

Saved game reviews use a quick Stockfish baseline and selectively recheck
critical positions within a preset search budget. Existing reviews can be
updated by reanalysing the game.

Add another chapter when a topic has a distinct decision, defensive resource
or technique to practise. Avoid splitting a paragraph solely to increase the
stage count. The six new middlegame courses include additional practice and
challenge positions.

## Remaining priorities

1. **Course quality** — expand original explanations and examples where learners
   struggle, review coach supplements for correctness, and add more varied
   mastery positions. Legal replay checks do not prove a line is strategically
   sound.
2. **Operations** — document and test database backup/restore, recovery after
   interrupted jobs, and deployment on another device. Continue mobile and
   accessibility checks.

Spaced repetition and weekly training plans are outside the current scope.
Lessons remain available for revisiting at any time.
Keep downloaded models, datasets and tablebases outside the repository.
