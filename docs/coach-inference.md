# Coach inference payload

The user message sent to the inference model is a JSON object with `task` and
`evidence`. The system message is assembled from
[`coach_prompts.yaml`](../ml/coaching/coach_prompts.yaml). The exact evidence varies
by task and position. The checked-in [example](coach-inference-example.json) is
the actual serialized structure for a synthetic knight fork. Its label and
continuation are illustrative, not a saved game or a Stockfish result.

Regenerate it with `python -m scripts.export_coach_example` in the backend Python
environment. To inspect a real saved move without calling the model, run
`docker exec gambit-backend-1 python -m ml.coaching.export_payload --analysis-id 5 --ply 1`
with the desired review ID and ply. The output contains game positions, so keep it
local if the game is private. `sources_for` flattens nested objects into dotted source IDs.
Lists of squares stay together. Each tactical candidate and line event stays
together as one object. The inference output cites these IDs.

## Review fields

| Prefix | Meaning and use |
| --- | --- |
| `task` | The coaching task, such as `review`, `exploration`, `hint`, or `lesson`. |
| `before.fen`, `after.fen` | Exact positions before and after the recorded move. FEN includes the turn, castling, en passant and move counters. |
| `before.side_to_move`, `after.side_to_move` | The side whose turn it is in each position. Use these to keep alternatives and replies separate. |
| `*.pieces.<colour>.<piece>` | Squares occupied by that colour's piece type, for example `before.pieces.white.knight: ["e5"]`. Empty types are omitted. |
| `*.castling_rights` | FEN castling rights, such as `KQkq` or `-`. |
| `*.en_passant_square` | En passant target square, or null. |
| `played.colour`, `played.san`, `played.label` | Who played the recorded move, its SAN notation and the classifier label. |
| `played.facts.*` | `san`, `side`, `piece`, `from`, `to`, `attacks_enemy_pieces_after` (piece, square, defenders), `gives_check`, `checkmate`, `material_change_for_mover`; `captures` and `castling` when applicable. |
| `learner_colour` | The owner's colour if known, otherwise null. |
| `move_delta.mover/san/uci` | Mover colour, SAN and coordinate move. UCI includes promotion when relevant. |
| `move_delta.moving_piece_before/after` | Colour, type and square of the moved piece, including its promoted type. |
| `move_delta.influence_before/after` | `controlled_squares` are geometric attacks by that piece. `attacks` lists enemy occupants and `protects` friendly occupants, each with colour, piece and square. |
| `move_delta.lost_control/gained_control` | Squares the moved piece stopped or started controlling. Other friendly pieces may still control them. |
| `move_delta.new_absolute_pins` | Newly pinned pieces, by colour and square. An absolute pin restricts moves that would expose the king. |
| `move_delta.mover_motif_candidates` | Fork, absolute pin, relative pin or skewer candidates from the moved piece. Targets include their colour, type and square. These are geometric observations, not guaranteed wins. |
| `move_delta.new_ray_motif_candidates` | Newly aligned sliding-piece attacks, including discovered pins and skewers. |
| `move_delta.passed_pawns_after` | Passed pawn squares for each side. No enemy pawn is ahead on the same or adjacent files. |
| `move_delta.legal_opponent_moves` | All legal replies in SAN. Legal does not mean good. |
| `move_delta.legal_opponent_candidates` | Replies that capture, check, create a motif candidate or land on a square the moved piece no longer controls. Each contains colour, SAN, UCI, captured type, check flag, lost-control square, attacked pieces and motif candidates. |
| `move_delta.note` | Reminder that geometric clues and legal replies may be unsound. |
| `alternative_facts` | Board facts for the engine's preferred move from the original position, or null when the played move is already preferred. |
| `alternatives_from_before` | Up to two engine lines for the original mover. `moves` has colour and SAN, `events` has board-derived details, and `capture_facts` lists captured piece types and checks. |
| `opponent_options_from_after` | Up to three engine lines after the played move, including board-derived events. |
| `hypothetical_reply_from_after` | Engine continuation from the position after the played move, or null. It contains `moves`, `events` and `capture_facts` as above. |

An event includes the mover's colour, SAN, source piece, capture and check flags,
captured piece type, castling, promotion and motif candidates. Only the first
six plies are included in these event lists. The capture summary counts captures
along the supplied line, not a forced material outcome.

## Two-stage output

Inference returns an object such as

```json
{"inferences":[{"inference":"White's knight on f7 checks the king on h8 and attacks the queen on d8.","evidence":["move_delta.mover_motif_candidates.0"]}]}
```

The formatter receives `{"task":"review","inferences":[...]}` only. It does not
receive the board. It returns `played` and `alternative` arrays of up to eight short lines each.
The review displays four lines per page and enables the board line on the
last page of each section. Live exploration is limited to three sentences,
while lesson notes can contain twelve lines per chapter, four per page.
Other tasks use their own output shape. Unknown source IDs are rejected. The
application does not prove that an inference follows from its cited data.

Legal replies and tactical candidates are not exhaustive searches of future
positions. Engine lines provide additional continuations. Pins, forks and
skewers can be unsound, and a defended square may still be tactically unsafe.
The coach should qualify these cases and avoid claiming material is lost without
a verified sequence.


## Compact game-review input

Game-review inference receives named groups under `evidence`. The board fields
are FEN strings, while `move made now` describes the single recorded move.
The mover and learner colors are separate. `move effects` contains changed
control, attack and protection targets, and geometric tactical candidates.
Lost/gained/retained targets describe the moved piece only. Castling moves
two pieces and promotion changes the pawn's type.

`current move's alternatives` contains engine choices for the original mover.
`main opponent line` and any `opponent lines after` start after the recorded
move. No legal-move inventory is sent. Lines are suggestions, not game history.
Cite the exact group name in the inference's evidence list.

SAN (Standard Algebraic Notation) is human chess notation such as Nf7+.
UCI coordinate notation such as e5f7 is used internally and omitted from
this input. FEN (Forsyth-Edwards Notation) encodes the complete position,
turn, castling rights, en passant square and move counters.
Explored moves use the same compact representation. Other tasks use named
nested groups. Human predictions include ordered moves for both colors;
opening feedback includes the selected move, alternative and available reply.
Lesson input includes chapter text and engine warnings. Hints deliberately
omit solution moves and lines. Questions include the compact position and
recent conversation context.
