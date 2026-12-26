# Course research and review

The in-app notes are original summaries. These references informed the general
teaching approach and selected strategic topics. They are kept here for
maintainers to audit and are not presented as reading assignments.

* Chess.com, “The Minority Attack in Chess” — https://www.chess.com/blog/OnlineChessTeacher/the-minority-attack-in-chess-how-to-create-a-queenside-weakness
* Chess.com, “Transitioning to the Endgame” — https://www.chess.com/blog/Tricks-of-Chess/transitioning-to-the-endgame-finding-hidden-advantages
* Chess.com, “Chess Strategy” — https://www.chess.com/article/view/chess-strategy
* Chess.com, “Chess Gambit” — https://www.chess.com/terms/chess-gambit
* Lichess, Practice — https://lichess.org/en/practice

Opening and concept example moves are checked for legality with python-chess
in the test suite. Endgame continuations are calculated locally with Stockfish.
Legality does not establish that a move is best or that a position is won.
The local coach can add conceptual explanations from the reviewed notes.
Its optional prose is checked for format and unverified notation, but may
still contain mistakes. It never supplies moves for the board.

The app prepares and caches a supplement when a course is opened. To prepare
courses ahead of time, run `python -m ml.curriculum.precompute --kind opening`
inside the backend environment. Use `--lesson scotch` or `--limit 3` to
limit the work. Use `--kind endgame` or `--kind concept` for other courses.
The local language model is required for supplements. The authored chapters
and legal replays remain available if it is offline.

## Additional opening references

* Deutz Gambit and the Max Lange transition — https://www.thechesswebsite.com/deutz-gambit/
* Rousseau tactical examples and defensive alternatives — https://chessatlas.net/traps/rousseau
* Two Knights Defence — https://chessopeningacademy.com/openings/two-knights-defence/

The difficulty levels in `difficulty.py` are editorial teaching estimates.
They reflect prerequisites, forcing variations and planning demands for a
beginner. They are not Elo ratings or engine evaluations.

## Stockfish checks

Opening and concept examples are audited at depth 12. The audit compares each
scripted move with Stockfish's preferred move from the same position and records
alternatives when the estimated loss reaches 100 centipawns. Deliberate traps
remain in the lesson and are marked as examples. The coach receives the cached
position evidence. Depth-limited results can change with engine version or depth.

Run `python -m ml.curriculum.verify` in the backend container to populate the
cache. Use `--kind opening`, `--kind concept`, or `--lesson ID` to limit it.
Endgame practice checks moves with Stockfish at depth 15 and can use installed
Syzygy tables. Optional endgame replays are calculated on request.

The triangulation starting positions are drawn from the position examples at
https://chess-with-me.com/learn/endgame/triangulation . Gambit calculates its own
continuations locally.
