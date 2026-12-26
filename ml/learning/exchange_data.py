"""Original teaching positions and comparison lines for the exchange workshop."""

MODULES = [
  [
    "Count the defenders",
    [
      [
        "A defended pawn can still be taken",
        "6k1/8/2p2n2/3p4/4PN2/8/8/6K1 w - - 0 1",
        "e5 Nd7",
        "exd5 cxd5 Nxd5 Nxd5",
        "The d5 pawn has two defenders, c6 and Nf6. e5 attacks the knight with tempo and keeps the pawn. The tempting sequence on d5 loses a knight for pawns.",
        "After exd5, count again after ...cxd5. Nxd5 allows ...Nxd5. Equal numbers of attackers at the start do not make every capture order safe.",
        "Why is taking twice on d5 dangerous?",
        "Look for a pawn move that attacks the knight."
      ],
      [
        "An equal pawn exchange",
        "6k1/8/2p5/3p4/4P3/8/8/6K1 w - - 0 1",
        "exd5 cxd5",
        "Kf2 dxe4",
        "exd5 exchanges the e-pawn for the d-pawn after ...cxd5. The resulting black pawn stands on d5 with no neighbouring pawn. The open e-file is less important when no rooks remain.",
        "Waiting with Kf2 permits ...dxe4, leaving Black with an extra pawn. Compare material after all recaptures.",
        "What remains after the recapture?",
        "Capture the pawn that attacks e4."
      ],
      [
        "A defender does not save a queen",
        "6k1/8/2p5/3q4/4P3/8/8/6K1 w - - 0 1",
        "exd5 cxd5",
        "Kf2 Qxe4",
        "A pawn can capture the queen on d5. The c6 pawn recaptures, but the exchange still wins a queen for a pawn. Compare the value of the pieces, not just the number of defenders.",
        "Moving the king allows ...Qxe4 and leaves the queen on the board. Defenders matter only after you count what each side gives up.",
        "Which capture wins material even after the recapture?",
        "The e4 pawn can capture diagonally."
      ],
      [
        "Pinned defenders",
        "4k3/4n3/8/3p4/4P3/8/8/4R1K1 w - - 0 1",
        "exd5",
        "Re2 dxe4",
        "After exd5 the knight on e7 cannot recapture on d5. Moving it would expose the king on e8 to the rook on e1. A pinned piece may attack a square geometrically while being unable to move.",
        "Re2 breaks the pin, and ...dxe4 takes the pawn. Check whether a defender can legally move after the position changes.",
        "Why can the knight not take on d5?",
        "Look down the e-file."
      ]
    ]
  ],
  [
    "Choose the recapture",
    [
      [
        "Two pawns can recapture",
        "e4 e5 Nf3 Nc6 Bb5 a6 Bxc6",
        "dxc6 d4 exd4 Nxd4",
        "bxc6 d4 exd4 Nxd4",
        "Both pawn recaptures are legal. ...dxc6 opens the c8 bishop's diagonal and keeps the b-pawn. White can play d4 and the central exchanges bring the knight into play.",
        "...bxc6 opens the b-file and retains the d-pawn. Both choices have trade-offs. Compare the files and development rather than assuming doubled pawns are always bad.",
        "Which recapture opens the c8 bishop's diagonal?",
        "Look at the d7 pawn."
      ],
      [
        "A pawn or a knight recapture",
        "d4 d5 c4 e6 Nc3 Nf6 cxd5",
        "exd5 Nf3 Be7",
        "Nxd5 Nxd5 exd5",
        "...exd5 keeps the f6 knight and establishes a central pawn. White can develop Nf3 while Black prepares ...Be7. The pawn structure guides later plans.",
        "After ...Nxd5 White can exchange knights on d5, followed by ...exd5. The final pawn structure can resemble the first line, but the knight pair is gone.",
        "What changes if Black recaptures with the knight?",
        "Compare the minor pieces remaining."
      ],
      [
        "Choose which pawn recaptures",
        "6k1/8/8/8/4b3/2NP4/8/6K1 w - - 0 1",
        "dxe4",
        "Nxe4",
        "Both the d3 pawn and c3 knight can take the bishop on e4. dxe4 keeps the knight on c3 and changes the pawn structure. Nxe4 activates the knight while retaining the d-pawn.",
        "Both captures win the bishop in this sparse example. Compare which squares the knight and pawns control afterward. In a full position, check counterattacks before choosing.",
        "Which recapture changes the pawn structure?",
        "Compare the d-pawn and knight recaptures."
      ],
      [
        "Review the whole decision checklist",
        "4k3/8/8/3q4/4N3/8/8/4K2R w K - 0 1",
        "Nf6+ Ke7 Nxd5+",
        "Nf2 Qf3",
        "Nf6+ moves the attacked knight with check and attacks the queen on d5. After ...Ke7, Nxd5+ captures it. A forcing counterattack can change the order of the exchange.",
        "Nf2 retreats without attacking the queen, allowing ...Qf3. Check whether a move can gain time before choosing a passive retreat.",
        "Which knight move checks and attacks the queen?",
        "Look for a knight check on f6."
      ]
    ]
  ],
  [
    "Decline or interrupt a trade",
    [
      [
        "A retreat keeps the bishop",
        "e4 e5 Nf3 Nc6 Bb5 a6",
        "Ba4 Nf6 O-O",
        "Bxc6 dxc6 d4",
        "The a6 pawn attacks Bb5. Ba4 preserves the bishop and pressure on the c6 knight. Bxc6 is also playable, exchanging bishop activity for a changed pawn structure.",
        "Retreating costs a tempo but keeps the bishop. Capturing changes the position permanently. Decide which future plan you prefer after Black's reply.",
        "When is preserving the bishop useful?",
        "Compare the bishop pair with the pawn structure."
      ],
      [
        "An apparent pin can be ignored",
        "e4 e5 Bc4 d6 Nf3 Bg4 Nc3 g6",
        "Nxe5 Bxd1 Bxf7+ Ke7 Nd5#",
        "Nxe5 dxe5",
        "The bishop on g4 pins the knight to the queen only relatively. After Nxe5, ...Bxd1 allows Bxf7+ and Nd5 mate in the displayed line. Black has alternatives, including ...dxe5.",
        "A forcing attack on the king can outweigh the queen, but only when the full sequence works. Check the king's escape squares before leaving a queen en prise.",
        "Why is the knight allowed to move?",
        "Look at checks after the queen is captured."
      ],
      [
        "A defender tied to the king",
        "3k4/3n4/8/4p3/3P4/8/8/3R2K1 w - - 0 1",
        "dxe5",
        "Re1 exd4",
        "dxe5 opens the d-file. The knight on d7 appears to defend e5, but moving it would expose the king on d8 to the rook on d1.",
        "Re1 removes the pinning rook from the file. Black can then take the d4 pawn. A defender's legal options change after every move.",
        "Why can the knight not recapture?",
        "Trace the d-file after the pawn moves."
      ],
      [
        "Attack the recapturing piece",
        "e4 e5 Nf3 Nc6 Nxe5 Nxe5",
        "d4 Ng6",
        "f4 Nc6",
        "d4 attacks the knight on e5 while opening the centre. The knight must respond to the threat. White develops a central plan instead of assuming every exchange requires an immediate recapture.",
        "f4 also attacks e5, but it weakens the king and changes the pawn structure. Compare the cost of the tempo you gain.",
        "Which pawn attack keeps the king's shelter intact?",
        "Look at the d-pawn."
      ]
    ]
  ],
  [
    "Compare the pieces that remain",
    [
      [
        "Bishop pair or damaged pawns",
        "e4 e5 Nf3 Nc6 Bb5 Nf6 d3 Bc5",
        "Ba4 O-O O-O",
        "Bxc6 dxc6 O-O",
        "Ba4 preserves the light-squared bishop and prepares to castle. Bxc6 trades the bishop for the knight and gives Black a bishop pair with doubled c-pawns. Neither feature alone decides the position.",
        "Ask whether the centre will open for the bishops or remain blocked around the pawns. The value of a bishop pair depends on the position.",
        "What compensation can Black receive for doubled pawns?",
        "Count the bishops after Bxc6."
      ],
      [
        "Activate the king before chasing",
        "6k1/8/4b3/3N4/2P1P3/8/8/6K1 w - - 0 1",
        "Kf2 Bd7",
        "Nf4 Bd7",
        "The knight on d5 is defended by both c4 and e4. Kf2 improves the king while preserving the central knight. The bishop can reposition, but its attack on d5 does not win material.",
        "Nf4 attacks the bishop on e6 and gains a tempo, but abandons the central square. Compare the knight's activity with the king's route.",
        "Is the attacked knight actually in danger?",
        "Count the pawn defenders before moving the knight."
      ],
      [
        "Choose the resulting pawn ending",
        "8/8/4k3/3r4/8/8/3RP3/6K1 w - - 0 1",
        "Rxd5 Kxd5",
        "Rd3 Rxd3 exd3",
        "Rxd5 Kxd5 removes the rooks and leaves an e-pawn against the black king. Rd3 Rxd3 exd3 produces a d-pawn instead. King distance and whose turn it is determine whether the pawn can promote.",
        "A rook trade is only as good as the resulting king-and-pawn ending. Count routes to the promotion square in both lines.",
        "Which pawn remains after each rook exchange?",
        "Trace the recapture by the e-pawn."
      ],
      [
        "Prepare a structural exchange",
        "d4 d5 c4 e6 Nc3 Nf6 cxd5 exd5 Bg5 Be7 e3 c6 Nf3 O-O",
        "Qc2 Nbd7 b4",
        "b4 a6 a4",
        "Qc2 prepares the queenside plan while keeping the option to develop. After ...Nbd7, b4 starts the minority advance toward c6. The timing matters because the centre can open.",
        "Immediate b4 commits to the advance. Compare the opponent's central counterplay before pushing another pawn.",
        "Why prepare the minority advance?",
        "Look at development and the c6 target."
      ]
    ]
  ],
  [
    "Simplify with a purpose",
    [
      [
        "Trade queens when the ending is won",
        "6k1/5ppp/2p5/3q4/4Q3/8/5PPP/R5K1 w - - 0 1",
        "Qxd5 cxd5 Ra2",
        "Qe7 Qd4",
        "Qxd5 cxd5 removes queens while White retains an extra rook for a pawn. Ra2 keeps the rook available for activity. The safer ending makes the material advantage easier to use.",
        "Qe7 keeps queens on the board and allows ...Qd4, with threats against f2. Even when ahead, check the opponent's forcing moves.",
        "How does the queen trade change the winning task?",
        "Look at what remains after ...cxd5."
      ],
      [
        "Check before entering a pawn ending",
        "6k1/5ppp/8/4p3/3qQ3/8/5PPP/6K1 w - - 0 1",
        "Qa8+ Qd8 Qxd8#",
        "Qxd4 exd4",
        "Qa8+ forces a defence along the back rank. After ...Qd8, Qxd8 is mate in this diagram. Check the forcing sequence before agreeing to a queen exchange.",
        "Qxd4 exd4 removes queens but gives Black a passed d-pawn. The immediate tactical opportunity makes the quiet simplification unnecessary.",
        "Which forcing move changes the decision?",
        "Look for a check on the eighth rank."
      ],
      [
        "Take the free rook",
        "6k1/8/8/8/3r4/8/3R4/6K1 w - - 0 1",
        "Rxd4",
        "Rd1+ Kf7",
        "Rxd4 takes an undefended rook. White keeps a rook, so this is a material win rather than an equal exchange. Check the whole board for a recapture before taking.",
        "Rd1+ gives a check but leaves the black rook on d4. A forcing move is less useful when a safe capture wins material immediately.",
        "Is this an exchange or a free capture?",
        "Trace the rook from d2 to d4."
      ],
      [
        "Trade into a pawn ending carefully",
        "8/5k2/5p2/3pP3/3P1K2/8/8/8 w - - 0 1",
        "exf6 Kxf6 Ke3",
        "Kf3 fxe5",
        "exf6 Kxf6 removes the adjacent pawns and brings the black king toward the centre. Ke3 improves the white king. Compare the remaining d-pawns and count king access before choosing this exchange.",
        "Kf3 allows ...fxe5, changing which pawn survives. In pawn endings a single tempo can matter, so calculate the race before committing.",
        "Which king gains access to the centre?",
        "Follow the black king after the capture."
      ]
    ]
  ],
  [
    "Timing and keeping tension",
    [
      [
        "Keep the choice open",
        "e4 e5 Nf3 Nc6 d4",
        "exd4 Nxd4",
        "d6 dxe5",
        "...exd4 is a standard response to the Scotch. White recaptures with a knight, opening the centre and developing actively. Black could instead support e5 with ...d6, leaving White a choice about the centre.",
        "After ...d6, dxe5 changes the structure again. Compare development and king safety in both resulting positions.",
        "What does the central capture give White?",
        "Follow the recapture on d4."
      ],
      [
        "A central break can change the trade",
        "d4 d5 c4 e6 Nc3 Nf6 cxd5 exd5 Bg5 Be7 e3 c6",
        "Bd3 O-O Nf3",
        "Bxf6 Bxf6",
        "Bd3 develops the bishop while retaining the pin on f6. Bxf6 exchanges bishop for knight and allows ...Bxf6, changing the minor-piece balance. Decide whether removing the knight helps the plan.",
        "A pin can be useful while it lasts. Trading immediately removes the pin and activates a black bishop.",
        "What does the opponent gain when the pin is released?",
        "Look at the bishop's recapture on f6."
      ],
      [
        "A forcing move before a capture",
        "4q3/4k3/8/3R4/8/8/8/6K1 w - - 0 1",
        "Re5+ Kd7 Rxe8",
        "Rd7+ Kxd7",
        "The checking skewer works because the queen is behind the king on the e-file. White wins the queen after the king moves. The alternative check loses the rook.",
        "When considering a trade, first examine checks and threats that change the move order. Verify that the intended follow-up is legal.",
        "Which forcing move wins the queen?",
        "Find the e-file check."
      ],
      [
        "A rook changes the calculation",
        "6k1/8/2p2n2/3p4/4PN2/8/8/3R2K1 w - - 0 1",
        "exd5 cxd5 Nxd5 Nxd5 Rxd5",
        "e5 Nd7",
        "The rook on d1 changes the capture sequence. After exd5 cxd5 Nxd5 Nxd5, Rxd5 recaptures the knight. White has exchanged a pawn and knight for two pawns and a knight.",
        "Without the rook on d1 the same sequence would lose a piece for pawns. e5 also attacks the knight, but the direct exchange now has a concrete material payoff.",
        "How does the rook change the final material count?",
        "Follow every capture on d5 to the end."
      ]
    ]
  ]
]

INTRODUCTIONS = (
    "List attackers and defenders, then calculate captures in order. A pinned defender may be unable to move, and a defended queen can still be worth taking.",
    "When a capture is forced, compare every legal recapture. Pawn recaptures change files and structure, while a piece recapture may improve activity. Look for checks before assuming a recapture is mandatory.",
    "A trade offer gives you choices. Retreat, counterattack, or play a forcing move if the threat allows it. Check the opponent's strongest response before relying on an intermediate move.",
    "Compare the jobs of the pieces left on the board. Bishops need open diagonals, knights need useful squares, and a trade can activate the opponent's pieces. Judge the resulting position and the timing.",
    "When ahead, exchanges often reduce counterplay. Check the actual ending first. Passed pawns, king activity, and immediate tactical threats can make an apparently simple trade undesirable.",
    "When two defended pieces face each other, you can often keep the tension. Ask who benefits from capturing now, whether a better move gains time, and what your opponent can do if you wait.",
)
