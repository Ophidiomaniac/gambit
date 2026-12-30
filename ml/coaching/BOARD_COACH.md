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

## Review lessons

Board lessons are available for Good, Inaccuracy, Mistake, Miss, Blunder,
Great, Brilliant and Tricky. Each step groups the effects of one move.
Played replies and alternatives use up to eight plies per line. Shared prefixes
are rewound at one second per move. Repeated positions and capture sequences
are identified using the board, side to move, castling and en-passant rights.
Optional Maia lines are added when available and not already represented.

Speech progress selects the current highlight. Without speech, select a
sentence to inspect its cue. Orange marks the move, red an attack, blue a
defence, white control, yellow an even trade, green a favourable capture and
pink the opponent's reply in a favourable trade.

N and P navigate coach steps. L shows an available line and R returns to the
current board view. Arrow keys navigate the recorded game during a guided
lesson.

## Evidence and limits

Legal moves and board geometry supply the observations. Control is shown only
for empty squares the opponent can legally reach on the next move. Defences
are limited to friendly pieces currently under legal capture threat.
Capture-only searches include counter-captures on other squares and deduplicate
final positions. They are bounded to seven plies and 600 nodes. When the
search cannot finish, the outcome is left uncertain. Quiet moves and
intermediate checks require engine analysis. A material estimate is not proof
of a forced win.

## Chat

Coach chat runs only on submission. It sends a compact game score for
reference and detailed evidence for the resolved move. Chat uses the
inference and formatter pipeline and has no speech narration. The active
move's conversation is kept in browser session storage. Asking about another
move replaces it. Chat line buttons replay the saved engine continuations.
