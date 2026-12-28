"""Reading chapters for learning to review a game without an engine."""

THEORY = (
    (
        ("Take a position snapshot", "Start from the position before the move. Count material, locate both kings, and note whose turn it is. Identify open files, pawn weaknesses and the least active piece."),
        ("Separate facts from impressions", "A passed pawn or an open file is a fact. Calling a side better is a judgment. Write down the features that support your judgment and the features that argue against it."),
        ("Use a simple evaluation", "Choose White better, roughly equal or Black better, and use a small advantage when the evidence is modest. You do not need a numerical score. Reassess when a forcing line changes the position."),
        ("Record your first impression", "Write a short note before looking at the engine. Name one important feature and one uncertainty. You can revise the note after calculating a candidate."),
    ),
    (
        ("Ask what changed", "Compare the position with the previous move. Which squares lost a defender? Did a file open or a piece become loose? Start with concrete changes."),
        ("Imagine a free turn", "Ask what the opponent would do if you passed. Look for checks, captures and direct threats. Check whether the threat is legal and whether a counterattack can meet it."),
        ("Compare ways to respond", "A threat can be met by defending, moving, exchanging or creating a stronger threat. Calculate the opponent's forcing reply to each serious option."),
        ("Write a threat note", "Name the threatened piece or square, the likely reply and why it matters. If the threat is uncertain, say so and list the line you would investigate."),
    ),
    (
        ("Build a candidate list", "Before choosing a move, list two or three candidates. Include forcing moves and a quiet improvement. Give each a purpose in your own words."),
        ("Compare plans", "A candidate may improve development, change the pawn structure or create a target. Compare the likely replies and the position after each plan, not just the first move."),
        ("Avoid hindsight", "During a game you may not see the best move. In review, record what you considered and what you missed. A useful note explains the decision you faced."),
        ("Choose a provisional move", "Pick the move you would play and explain the trade-off. Keep another candidate if the position is close. Check the opponent's best reply before settling on your choice."),
    ),
    (
        ("Calculate without moving pieces", "Visualise the first candidate, the strongest reply and your next move. Update the board after captures and castling. Pause when a line becomes quiet."),
        ("Check the defensive resource", "Look for checks, captures, interpositions and counterattacks for the other side. A beautiful line against a cooperative reply is insufficient."),
        ("Evaluate the endpoint", "At the end of the line, recount material and assess king safety, activity and pawn structure. Compare that endpoint with the starting position."),
        ("Know when to stop", "If a line branches too much, record the unresolved question. You can return to it later. Keep your analysis useful by distinguishing a verified line from a guess."),
    ),
    (
        ("Annotate the decision", "For a critical move, write what you intended, what the opponent threatened and which candidate you missed. Include a short line when it clarifies the point."),
        ("Explain a mistake fairly", "Identify the first decision that changed the position. Avoid judging every later move by the final result. A lost game can contain good decisions."),
        ("Explain a good move", "Describe the move's purpose and the defence it meets. Strong play can be quiet. If you found a sacrifice, show the compensation and the opponent's alternatives."),
        ("Use the engine as a check", "Only after writing your own note, compare it with the reference. If the engine disagrees, find the missing reply or positional feature. Keep the lesson in your own words."),
    ),
    (
        ("Review a whole game", "Choose a few turning points: an opening decision, a change in the centre, a tactical moment and an ending. You do not need a note on every move."),
        ("Classify the cause", "Was the issue a missed threat, an incomplete calculation, a poor plan or time pressure? Describe the cause so that the lesson can guide your next game."),
        ("Make a practical takeaway", "Turn the review into one action, such as checking the opponent's forcing replies before a pawn break. Tie the action to a position where it would have helped."),
        ("Repeat the process", "Open one of your own games in the library. Pause before a critical move, write your assessment and candidates, then use the saved review to test your conclusions."),
    ),
)
