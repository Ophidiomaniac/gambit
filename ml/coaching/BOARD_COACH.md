# Board review coaching

Game reviews default to board mode. The review stores Stockfish's candidate
lines with the analysis. The board coach replays those lines and derives
observations from the legal position when a move is opened.

## Modes

- Board uses deterministic observations and templates. It makes no automatic
  language-model requests.
- Hybrid uses board observations for most moves. Serious errors and standout
  moves without a concrete tactical clue may be sent to the existing inference
  and formatter pipeline when engine lines are available.
- LLM uses the existing inference and formatting pipeline for eligible moves.
  It can be slower and may produce unsupported explanations.

Choose the mode in the library or before reanalysis. Changing the selection
does not rewrite an existing review. The prompts and model pipeline remain
available for hybrid, LLM and on-demand chat.

## Evidence and limits

Each observation includes the exact replay path, position, squares and arrows.
Orange shows the move, red an attack, blue a defended piece and white a
controlled square. A single observation is displayed at a time. The board
stays at its preview position until the learner returns or navigates.

Legal replay checks moves, captures, checks, promotions and castling.
Attack maps and pin geometry identify tactical candidates. A bounded
capture-only search evaluates recaptures on the target square, including
legal moves and promotions. It can miss quiet moves, intermediate checks,
threats elsewhere and deeper tactics. Its material balance is an estimate,
not a proof of a forced win. If the search exceeds its limit or the
hypothetical position is invalid, no exchange claim is made.

Square-control counts are geometric evidence, not a guarantee that a piece
can safely occupy the square. Stockfish supplies the candidate continuations.
Only distinct, similarly scored alternatives are offered, up to three, using
a 35-centipawn window or the same mate score.

## Chat

Coach chat runs only on submission. It sends a compact game score for
reference and detailed evidence for the resolved move. Chat uses the
inference and formatter pipeline and has no speech narration. The active
move's conversation is kept in browser session storage. Asking about another
move replaces it. Chat line buttons replay the saved engine continuations.
