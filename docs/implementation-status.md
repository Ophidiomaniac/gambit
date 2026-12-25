# Gambit implementation status

This compares the current local application with the original project plan. The plan has been adjusted to use MySQL, one saved analysis per game, one-way coaching, and Maia predictions without external master-game retrieval.

## Phase 1A · Chess foundation — implemented

React and FastAPI workspace, legal board play, PGN/FEN loading, navigation, and Stockfish analysis are available. Board analysis remains temporary.

## Phase 1B · Chess.com integration — implemented

Rapid archive import, deduplication, metadata, filtering, progress and manual refresh are available. The library also accepts PGNs and supports future bot games.

## Phase 1C · Game analysis — implemented with follow-up work

Game review persists classifications, evaluation graphs, engine lines and saved branches. Reanalysis overwrites the single result while retaining user branches. The current Quick, Standard and Deep presets use fixed limits per position. Adaptive deepening of critical positions and classifier calibration remain improvements.

## Phase 2 · Personal coach — implemented with follow-up work

The local model explains verified moves and saved branches. Explanations follow one-way steps, and explored moves can receive individual feedback. The diagnostic taxonomy has initial board-derived tags and needs broader coverage and validation. Conversational follow-up was deliberately removed.

## Phase 3 · Human-level context — implemented for local use

Maia-3 runs locally and supplies up to three 2600-rated lines and one line using the current Gambit rating. These are model predictions. The original master-game retrieval and external sample requirement was removed at the user's request. A systematic rating-checkpoint benchmark remains open.

## Phase 4 · Personal training — in progress

Personal positions are drawn from analyzed games, shuffled, graded and tracked with a provisional puzzle rating. The practice board supports retry and free exploration after solving. General puzzle import, a persistent spaced-repetition schedule, adaptive difficulty and broader motif validation remain.

## Phase 5 · Opening trainer — first release implemented

Eight guided White and Black opening lines include interactive recall challenges, position-based transposition handling for the London lines, separate completion tracking, and automatically generated Maia continuations. Broader repertoires, spaced repetition and mastery calibration remain.

## Phase 6 · Human-like practice — planned

Build playable Maia opponents, adjustable strength and styles, bot-game storage, guided opening practice and post-game feedback.

## Phase 7 · Endgame trainer — planned

Add guided endgame exercises, mate and pawn-ending lessons, and Syzygy tablebase integration. Store tablebases on D:.

## Phase 8 · Adaptive coach — planned

Add weekly training plans, long-term revision priorities, milestones and adaptive reports. Evaluate whether retrieval and prompting need further improvement before considering fine-tuning.

## Recommended next milestone

Expand the opening repertoire and add spaced repetition. Review retention archives ten oldest games at 30 completed reviews, preserving compact statistics and solved-puzzle totals. Phase 4 still needs a persistent review schedule, general-puzzle source and difficulty calibration. Keep all downloaded datasets on D: or in the database.
