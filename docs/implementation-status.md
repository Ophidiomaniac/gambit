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

1. **Spaced repetition** — schedule due game puzzles, general puzzles and
   lesson positions across sessions. Keep solved status separate from review
   due dates, and allow learners to revisit a topic.
2. **Adaptive training plans** — turn recurring weaknesses and due work into
   a manageable weekly plan with milestones and progress reports.
3. **Endgame tablebases** — add optional Syzygy probing for supported positions,
   with files stored outside the repository in the configured assets directory.
   Current endgame practice uses Stockfish.
4. **Analysis and rating calibration** — benchmark brilliant/tricky labels,
   tactical tags, Maia predictions and the Gambit estimate against a reviewed
   sample. Add adaptive analysis depth for critical positions.
5. **Course quality** — expand original explanations and examples where learners
   struggle, review coach supplements for correctness, and add more varied
   mastery positions. Legal replay checks do not prove a line is strategically
   sound.
6. **Operations** — document and test database backup/restore, recovery after
   interrupted jobs, and deployment on another device. Continue mobile and
   accessibility checks.

The next suggested milestone is spaced repetition followed by the weekly plan.
Keep downloaded models, datasets and tablebases outside the repository.
