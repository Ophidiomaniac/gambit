"""Theory chapters for the exchange decisions masterclass."""

THEORY = (
    (
        ("Count the whole exchange", "Start with the threatened piece and list each attacker and defender. Count legal captures in the order they occur. A pinned defender may not be able to recapture, and a newly opened line can add another attacker."),
        ("Compare values", "A defended queen can still be worth taking with a pawn. Approximate values help with the first count, then check the resulting position for checks, loose pieces and promotion threats."),
        ("Check the final position", "Continue until the forcing captures end. Note which pieces remain, whose turn it is and whether either king is exposed. Recount after each capture instead of relying on the starting numbers."),
        ("Decision checklist", "Before taking, ask whether the recapture is legal, whether the material balance changes and whether you have a stronger forcing move."),
    ),
    (
        ("Choose the recapturing piece", "When several pieces can recapture, compare their jobs. A pawn recapture may open a file or leave a weak pawn. A piece recapture can gain activity but may abandon an important square."),
        ("Inspect the files", "Look at the pawn structure after each choice. An open file matters when a rook can use it, and doubled pawns can be useful if they control important squares."),
        ("Consider move order", "Check whether a check or threat can be inserted before recapturing. Calculate the opponent's strongest response and make sure you can still recover the material."),
        ("Decision checklist", "Name the square each recapturing piece leaves and the square it reaches. Compare the resulting development, pawn targets and king safety."),
    ),
    (
        ("Recognise a trade offer", "An attacked piece can often retreat, defend, capture or counterattack. First establish whether the threat is real and whether ignoring it permits a stronger reply."),
        ("Retreat with a purpose", "A retreat can preserve a valuable bishop or knight, but costs time. Compare the new square with the piece's current job and ask whether the opponent gains a useful tempo."),
        ("Use forcing alternatives", "Look for checks and captures that alter the move order. A counterattack works only if the opponent cannot simply take your piece or make a stronger threat."),
        ("Decision checklist", "Compare accepting, retreating and counterattacking. Calculate at least the opponent's best reply before choosing."),
    ),
    (
        ("Value the remaining pieces", "A trade changes which pieces can carry out the plan. A bishop likes open diagonals and a knight likes stable central squares. Ask which side benefits from removing the other piece."),
        ("Look beyond material", "A doubled pawn or bishop pair is a feature, not a verdict. Check whether the pawns can be attacked and whether the bishops have useful diagonals."),
        ("Compare the ending", "Before trading rooks or queens, picture the king and pawn ending. Count king routes, passed pawns and waiting moves. The side with more activity may welcome an exchange."),
        ("Decision checklist", "Identify the best and worst placed pieces for both sides. Trade when the resulting activity or structure improves your plan."),
    ),
    (
        ("Simplify with a goal", "When ahead in material, exchanges can reduce the opponent's threats. First check whether the resulting ending is actually favourable."),
        ("Check forcing moves", "Before exchanging queens, look for checks and captures. A tactical win may be available, or the opponent may have a forcing reply that changes the ending."),
        ("Calculate pawn endings", "When the last pieces come off, count king moves to key squares and compare pawn promotion routes. Opposition and the side to move can reverse the result."),
        ("Decision checklist", "Write down what remains after the final recapture. Choose the simplification only when you can describe how to make progress."),
    ),
    (
        ("Recognise tension", "Two pieces or pawns may attack each other while both are defended. You can often leave the tension in place. Compare who benefits from making the capture first."),
        ("Compare waiting moves", "Improve a piece, defend a target or prepare a pawn break while the tension remains. Check whether the opponent can profitably capture on their next turn."),
        ("Calculate forcing alternatives", "A check or counterattack may change the order of captures. Trace the opponent's replies and look for a newly opened file or diagonal."),
        ("Decision checklist", "Compare taking now, waiting and forcing a response. Reassess after the opponent's best reply, especially when the king is exposed."),
    ),
)
