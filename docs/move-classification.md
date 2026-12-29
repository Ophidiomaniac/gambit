# Gambit move classification

Gambit's labels are an in-house approximation. They do not reproduce Chess.com's proprietary classifier.

## Inputs

Stockfish evaluates the position before and after the played move and supplies ranked candidate lines. Scores use White's perspective. Gambit converts the numeric score to an estimated win probability with `1 / (1 + exp(-clamp(score, -2000, 2000) / 250))`, then switches to the mover's perspective. Mate scores use a large signed value. These probabilities are a heuristic, not calibrated win rates.

## Decision order

1. **Miss** when a legal mate in one existed and the played move did not checkmate. This overrides book and other labels.
2. **Book** when the position and move match the small curated opening list and the probability loss is at most 4 percentage points.
3. **Brilliant** when the move is the engine's first choice, the mover has at least 40% estimated winning probability, the move is not forced, and a genuine sacrifice or tactical offer is detected. A pawn move qualifies only in a kings-and-pawns ending with a genuine offer and a verified immediate winning continuation. Winning promotion needs local Syzygy confirmation unless the continuation checkmates.
4. **Great** for a non-forced first choice when the second candidate is at least 10 probability points and 100 centipawns worse than the position's leading evaluation.
5. **Best** for the first choice or a forced legal move.
6. **Miss** when the mover's probability falls from at least 75% to at most 55%.
7. Otherwise use probability loss. At most 2 points is **Excellent**, at most 5 is **Good**, at most 10 is **Inaccuracy**, at most 20 is **Mistake**, and above 20 is **Blunder**.
8. A non-forced Good or Inaccuracy can become **Tricky** when it creates a fork or mate threat that the first engine choice does not create.

Sacrifice detection checks whether the opponent can capture the moved piece and whether a material deficit remains after a recapture. The principal variation is used to check the subsequent tactical sequence. These heuristics can disagree with other sites or change with engine depth.

## Accuracy

Game accuracy is the average credit across a player's moves. Book, Excellent, Best, Great, Brilliant and Tricky earn 1 point each. Good earns 0.5 points. Error labels earn 0 points. Every classified move, including forced moves, is in the denominator. The profile uses the same rule across the owner's analyzed moves.

This is a simple Gambit classification rate, and does not reproduce Chess.com's CAPS2. Older archived phase summaries lack per-phase class counts and use the share without recorded errors as an estimate.
