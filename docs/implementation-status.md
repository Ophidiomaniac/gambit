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

Openings have ten main stages. Concept courses have five and endgames have
four actionable stages after the introduction. Introductions contain four or
five smaller study chapters. The interface groups stages into Learn, Practise
and Apply, Master or Review, with one group expanded at a time. A chapter
selector lets learners jump directly to a topic and progress is saved.

Add another chapter when a topic has a distinct decision, defensive resource
or technique to practise. Avoid splitting a paragraph solely to increase the
stage count. The six new middlegame courses include additional practice and
challenge positions.

## Remaining priorities

1. **Analysis and rating calibration** — benchmark brilliant/tricky labels,
   tactical tags, Maia predictions and the Gambit estimate against a reviewed
   sample. Add adaptive analysis depth for critical positions.
2. **Course quality** — expand original explanations and examples where learners
   struggle, review coach supplements for correctness, and add more varied
   mastery positions. Legal replay checks do not prove a line is strategically
   sound.
3. **Operations** — document and test database backup/restore, recovery after
   interrupted jobs, and deployment on another device. Continue mobile and
   accessibility checks.

Spaced repetition and weekly training plans are outside the current scope.
Lessons remain available for revisiting at any time.
Keep downloaded models, datasets and tablebases outside the repository.
