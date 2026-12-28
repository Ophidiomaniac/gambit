"""Reading chapters for the calculation masterclass."""

THEORY = (
    (
        ("Start with the position", "Before searching for a move, identify the side to move, king safety, loose pieces and the last move's threats. Ask what would happen if you passed. An urgent threat may change the whole candidate list."),
        ("Generate a short list", "Look for checks, captures and direct threats, then add a useful quiet move. Name two or three serious candidates. A check deserves attention because it limits replies, but its forcing nature alone does not make it best."),
        ("Give each candidate a purpose", "A fork attacks two targets, a pin restricts a piece because of a more important target behind it, and a skewer attacks a valuable piece in front of another. Identify the actual targets and check whether the opponent can remove the threat."),
        ("Avoid first-move fixation", "Write a short reason for each candidate before calculating. If the first attractive move fails, return to the list. In the examples, compare the purpose of each move before replaying its consequences."),
    ),
    (
        ("Calculate from both sides", "After choosing a candidate, imagine the opponent's strongest reply. Start with their checks and captures, then examine threats and defensive moves. Repeat this process for your next turn."),
        ("Checks have exceptions", "A checking move can be captured, blocked or met by a king move. List the legal responses. A mating idea only works if each relevant defence fails; do not assume the opponent cooperates."),
        ("Count beyond the first capture", "After a capture, update the board and count the recaptures in order. A pin can disappear, a rook can enter an open file, and a defender can be overloaded. Stop only when the forcing sequence settles."),
        ("Compare endpoints", "At the end of each line, compare material, king safety, activity and pawn structure. If two lines are close, identify the practical difference and the opponent's remaining counterplay."),
    ),
    (
        ("Why quiet moves matter", "A quiet move neither checks nor captures, yet it can create a threat, improve a poorly placed piece or stop an enemy idea. Look for the piece that would be most useful on a better square."),
        ("Improve coordination", "Ask which pieces can join the same plan. Development, castling and a central pawn break can connect pieces or remove a tactical weakness. Calculate the opponent's response before assuming the improvement is safe."),
        ("Compare a check with a threat", "A check may help the king reach safety. A quiet threat can restrict the king or prevent counterplay. Picture both positions and ask which choice leaves the opponent fewer useful replies."),
        ("Find the right moment", "A good quiet move can be too slow if the opponent has a forcing threat. Check for immediate danger first, then compare improvements and pawn advances by looking at the opponent's next turn."),
    ),
    (
        ("Recognise a candidate sacrifice", "A sacrifice gives up material or offers it temporarily for a concrete return such as mate, development or lasting pressure. Notice when a piece seems pinned or attacked and a forcing move may change the order."),
        ("Prove the compensation", "Calculate acceptance, the strongest refusal and any countercheck. Name the gain explicitly. A spectacular-looking move is unsound if a simple defensive resource removes the compensation."),
        ("Look for intermediate moves", "An in-between check or threat can change a routine recapture. Before taking back a piece, inspect the opponent's king and undefended targets. Then verify that you can still recover the material."),
        ("Understand brilliant labels", "A brilliant move is not a single tactical pattern. Platforms use different criteria, often including soundness and a meaningful sacrifice. Focus on why a move works and which defensive alternatives it survives."),
    ),
    (
        ("Keep a mental board", "After each imagined move, remove the piece from its starting square, place it on its destination and remove any capture. Update whose turn it is. Castling moves two pieces and promotion changes the pawn's identity."),
        ("Track changed lines", "A vacated square can open a file or diagonal. Follow the rays of rooks, bishops and queens and note newly attacked or defended pieces. Keep both kings in view."),
        ("Rebuild the endpoint", "At the end of a line, name the remaining pieces and their squares. Check loose pieces, pawn structure and king safety. Return to the starting position before calculating another branch."),
        ("Use checkpoints", "For longer lines, pause after each forcing exchange and reconstruct the board. Replay the example one move at a time, then predict the next position without looking at the continuation."),
    ),
    (
        ("Test the best defence", "A move is only as good as its answer to the strongest reply. Try to refute your own idea with a countercheck, capture, retreat or defensive resource. Recalculate when the opponent has a choice."),
        ("Compare close alternatives", "Several moves may be good. Explain the trade-off between them instead of treating an engine's first choice as the only legal plan. Compare king safety, activity and future targets."),
        ("Check the final claim", "Before saying a move wins material or mates, verify the actual sequence. Check escape squares, interpositions and recaptures. A promising pattern is a starting point for calculation."),
        ("Build a repeatable routine", "Scan threats, list candidates, calculate the best defence, evaluate the endpoint and check once more before moving. Practice this routine in the challenges, then review the worked positions you found hardest."),
    ),
)
