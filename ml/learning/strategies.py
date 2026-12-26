"""Short, replayable studies of calculation, defence and pawn structures."""


def make_lessons(Lesson, ex):
    return (
        Lesson("minority-attack", "midgame", "Minority attacks",
               "Use fewer queenside pawns to create a target in the opponent's pawn majority.",
               "Prepare the advance with pieces and check whether the opponent can open the centre first.", (
            ex("d4 d5 c4 e6 Nc3 Nf6 cxd5 exd5 Bg5 Be7 e3 c6", "b4 O-O b5", "The b-pawn advances toward c6. Black can respond in several ways, so assess the resulting files and targets.", "Advance the b-pawn."),
            ex("d4 d5 c4 e6 Nc3 Nf6 cxd5 exd5 Bg5 Be7 e3 c6 Nf3 O-O b4 a6", "b5 cxb5 Nxb5", "After the exchange, the knight reaches b5. Compare the new targets with the activity Black receives.", "Challenge the queenside pawn chain.")),
               "A minority attack usually uses a and b pawns against a, b and c pawns. The aim is a durable weakness, often on c6, rather than immediate material. Coordinate rooks and bishops before advancing, and watch central counterplay."),
        Lesson("opposite-castling", "midgame", "Opposite-side castling",
               "Compare attacking speed when the kings castle on opposite wings.",
               "A pawn storm can expose your own king. Calculate forcing replies and central breaks first.", (
            ex("e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6 Be3 e5 Nb3 Be6 Qd2 Nbd7 O-O-O Be7", "f3 O-O g4", "f3 supports the centre and g4 prepares kingside space. Black has counterplay on the queenside.", "Support e4 before advancing the g-pawn."),
            ex("e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6 Be3 e5 Nb3 Be6 Qd2 Nbd7 O-O-O Be7 f3 O-O", "g4 b5", "Both sides start play toward the opposing king. Compare the threats created by each pawn advance.", "Start the kingside pawn advance.")),
               "With opposite-side castling, pawns can advance toward the enemy king without immediately uncovering their own. Count tempi to open a file, identify the defender's counterattack, and check whether a central break changes the race."),
        Lesson("piece-coordination", "midgame", "Piece coordination",
               "Improve pieces so they support a shared target and cover each other's weaknesses.",
               "An active-looking piece can still be misplaced if it has no support or useful next move.", (
            ex("e4 e5 Nf3 Nc6 Bc4 Nf6 d3 Bc5 O-O d6", "Re1 O-O c3", "Re1 supports the centre and c3 prepares d4. The pieces can now cooperate on the central break.", "Bring the rook to the e-file."),
            ex("e4 e5 Nf3 Nc6 Bc4 Bc5 b4 Bxb4 c3 Ba5", "d4 exd4 Nxd4", "The central advance opens lines for the bishop and queen. The knight recaptures on d4 and occupies the centre.", "Open the centre with the supported pawn.")),
               "Look for pieces defending one another, sharing targets and controlling complementary squares. Identify the least useful piece and improve it with a concrete purpose. Reassess after exchanges because coordination can change quickly."),
        Lesson("initiative-tempo", "midgame", "Initiative and tempo",
               "Use threats and developing moves to make the opponent respond while improving your position.",
               "A threat gains little if the opponent can answer it with a stronger counterattack.", (
            ex("e4 e5 Nf3 Nc6 Bc4 Bc5 b4 Bxb4", "c3 Ba5 d4", "c3 attacks the bishop and prepares central expansion. Black's retreat gives White time to challenge the centre.", "Attack the bishop with a pawn."),
            ex("e4 e5 Nf3 Nc6 Nxe5 Nxe5", "d4 Nc6 d5", "d4 attacks the knight and gains central space. The next pawn advance gains time again if the knight retreats to c6.", "Attack the knight with a central pawn.")),
               "A tempo is a turn used to achieve something useful. The initiative belongs to the side making threats that constrain replies. Check whether each threat improves your position and whether the defender can ignore it or counterattack."),
        Lesson("positional-sacrifices", "midgame", "Positional sacrifices",
               "Evaluate a material investment in terms of lasting activity, structure and king safety.",
               "Compensation can disappear after exchanges. Calculate forcing replies and compare the end position.", (
            ex("e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6 Be3 e5 Nb3 Be6 f3 Nbd7 Qd2 b5 O-O-O Rc8 g4", "Rxc3 bxc3 Bxb3 axb3", "Black exchanges a rook and bishop for both knights. White's queenside pawns are displaced, creating targets near the king. Compare this pressure with the material deficit.", "Consider the rook capture on c3."),
            ex("e4 c5 Nf3 Nc6 d4 cxd4 Nxd4 g6 Nc3 Bg7 Be3 Nf6 Bc4 O-O Bb3 d6 f3 Bd7 Qd2 Rc8 O-O-O Ne5 g4", "Rxc3 bxc3", "Black gives up the rook for a knight and damages White's pawn structure. Compare pressure near the king with the material cost; the sacrifice is a candidate to calculate.", "Examine the exchange on c3.")),
               "A positional sacrifice may buy a blockade, open lines, a strong square or long-term pressure. List the compensation explicitly, calculate the opponent's best way to return material, and test whether the benefits survive a queen trade."),
        Lesson("favourable-endgames", "midgame", "Transition to favourable endgames",
               "Compare the resulting endgame before exchanging queens or other pieces.",
               "A material edge alone does not guarantee an easy ending. Check king activity and passed pawns.", (
            ex("fen:r2q2k1/5ppp/8/2P5/3Q4/8/5PPP/R5K1 w - - 0 1", "Qxd8+ Rxd8", "The queens leave the board and the c-pawn remains passed. Compare rook activity and king access before advancing it.", "Consider exchanging queens on d8."),
            ex("fen:3r2k1/5ppp/8/2P5/3Q4/8/5PPP/R2q2K1 w - - 0 1", "Qxd1 Rxd1+", "The queen exchange leaves a rook ending. Check the back rank and the passed c-pawn before choosing a king route.", "Look for a queen exchange on d1.")),
               "Before simplifying, picture the exact ending after recaptures. Compare king activity, pawn weaknesses, passed pawns and rook placement. Sometimes keeping a piece is essential to stop counterplay or preserve the advantage."),
        Lesson("forcing-moves", "calculation", "Checks, captures and threats",
               "Start a calculation with forcing moves, then examine the opponent's replies.",
               "A check is only useful if its consequences are sound.", (
            ex("e4 e5 Bc4 Nc6 Qh5 Nf6", "Qxf7#", "Qxf7# works because the bishop protects the queen on f7. Check every escape square.", "Look for a protected queen check."),
            ex("e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5", "Na5 Bb5+ c6", "...Na5 attacks the bishop, but White can check on b5. ...c6 blocks the check and attacks the bishop.", "Find a forcing move that attacks the bishop.")),
               "Checks and captures narrow the reply set. Compare the resulting position before choosing a line."),
        Lesson("calculate-exchanges", "calculation", "Calculate exchanges",
               "Track each capture and recapture until the position becomes quiet.",
               "Count the final position, including loose pieces and checks.", (
            ex("e4 e5 Nf3 Nc6 Nxe5 Nxe5", "d4 Nc6 d5", "d4 attacks the knight on e5. After ...Nc6, d5 gains another tempo on the knight.", "Look for a central pawn attack on e5."),
            ex("e4 e5 Nf3 Nc6 Bc4 Nf6 d3 Bc5", "Bg5 h6 Bxf6 Qxf6 Nc3", "Bg5 pins the knight to the queen. After the exchange on f6, Nc3 develops into the new position.", "Pin the knight before deciding on the exchange.")),
               "Follow the recaptures in order and reassess activity when the material count is settled."),
        Lesson("visualize-position", "calculation", "Visualize the final position",
               "Keep track of changed squares as a line unfolds without losing sight of the kings.",
               "Notice which files open and which squares become available.", (
            ex("fen:8/4k3/3p4/4P3/3K4/8/8/8 w - - 0 1", "exd6+ Kxd6 Ke4", "After the pawn exchange both pawns disappear. Ke4 brings the white king closer.", "Calculate the pawn capture and king recapture."),
            ex("fen:8/3k4/4p3/3P4/4K3/8/8/8 w - - 0 1", "dxe6+ Kxe6 Kf4", "After ...Kxe6 the kings remain. Kf4 moves the white king toward the centre without stepping next to the enemy king.", "Follow the exchange, then find a safe king square.")),
               "Visualize the board after the last recapture. Reconstruct the remaining pieces before assessing the position."),
        Lesson("reply-tree", "calculation", "Compare defensive replies",
               "Calculate the opponent's most forcing response before committing to a plan.",
               "The line you expect may not be the opponent's best defence.", (
            ex("e4 e5 Nf3 Nc6 Bc4 Bc5 b4 Bxb4 c3", "Ba5 d4 exd4 Nxd4", "...Ba5 pins the c-pawn to the king. After d4 and ...exd4, Nxd4 restores central presence.", "Find a retreat that keeps the bishop active."),
            ex("e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5", "d5 exd5 Na5 Bb5+ c6", "...d5 challenges the attack on f7. Calculate the bishop check after ...Na5 before judging the line.", "Challenge the centre rather than waiting.")),
               "At each turn, consider the opponent's checks, captures and threats. A plausible reply is worth calculating even when it is inconvenient."),
        Lesson("meet-threats", "defense", "Meet direct threats",
               "Identify the opponent's immediate threat and choose a response that also improves your position.",
               "Check that your defence actually stops the threat.", (
            ex("e4 e5 Qh5 Nc6 Bc4", "g6 Qf3 Nf6", "...g6 attacks the queen. ...Nf6 then blocks its route to f7 while developing.", "Attack the queen and cover f7."),
            ex("e4 e5 Bc4 Nc6 Qf3", "Nf6 d3 d6", "...Nf6 blocks the queen's attack on f7. ...d6 supports the centre after d3.", "Develop a piece that interrupts the queen's line.")),
               "Name the threatened square first. A developing move that also blocks the threat can save a tempo."),
        Lesson("defend-f7", "defense", "Defend the opening king",
               "Respond to pressure on f7 without making unnecessary weaknesses.",
               "Avoid automatic pawn pushes when a piece can defend the square.", (
            ex("e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5", "d5 exd5 Na5", "...d5 challenges the bishop and centre. ...Na5 attacks the bishop after exd5.", "Look for a central counterattack."),
            ex("e4 e5 Nf3 Nc6 Bc4 Bc5 Ng5", "Nh6 d3 O-O", "...Nh6 covers f7. Castling after d3 improves king safety, although the knight is less central.", "Find a knight move that guards f7.")),
               "The f7 square is vulnerable early on. Compare a central counterattack with a direct defence and check the cost of each."),
        Lesson("defensive-trades", "defense", "Trade attacking pieces",
               "Use exchanges to reduce pressure when the resulting position is manageable.",
               "Trading queens or rooks can help the defender, but check the end position.", (
            ex("fen:6k1/5ppp/5n2/7q/8/8/5PPP/3Q1RK1 w - - 0 1", "Qxh5 Nxh5", "Qxh5 removes the attacking queen. After ...Nxh5, compare the remaining pieces and king safety.", "Look for a way to trade queens."),
            ex("fen:r3r1k1/5ppp/8/8/8/8/5PPP/R3R1K1 w - - 0 1", "Rxe8+ Rxe8", "Rxe8+ forces a rook exchange on e8. The remaining rook is active on the open file.", "Calculate the rook exchange on e8.")),
               "A trade can remove a dangerous attacker. Before exchanging, compare the remaining pieces and the king's safety."),
        Lesson("king-escape", "defense", "Create king safety",
               "Improve king safety before the opponent can open lines.",
               "Castling and creating an escape square both require checking the opponent's threats.", (
            ex("e4 e5 Nf3 Nc6 Bc4 Nf6 d3 Bc5", "O-O d6 c3", "O-O moves the king to safety and connects the rook with the centre. c3 supports a future d4.", "Look for a safe way to castle."),
            ex("e4 e5 Nf3 Nc6 Bc4 Bc5 d3 Nf6", "O-O d6 h3", "O-O shelters the king. h3 then controls g4, where a black piece might otherwise pin the knight.", "Secure the king before making a useful pawn move.")),
               "Check open files, enemy checks and escape squares. Improve the king's position while there is time."),
        Lesson("isolated-pawn", "structures", "Isolated queen's pawn",
               "Play with or against an isolated d-pawn using activity and blockade squares.",
               "The isolated pawn can support active pieces but may become weak after exchanges.", (
            ex("d4 d5 c4 e6 Nc3 Nf6 Nf3 c5 cxd5 exd5 dxc5 Bxc5", "Bg5 Be7 e3", "Bg5 develops with pressure on the knight. Black's isolated d-pawn gives space but can become a target.", "Develop with pressure while keeping the centre supported."),
            ex("fen:6k1/pp3ppp/5n2/3p4/3P4/2N2N2/PP3PPP/6K1 w - - 0 1", "Ne5 Ne4 Nxe4", "Ne5 uses the central square. After ...Ne4, Nxe4 exchanges a piece on the blockade square.", "Look for a knight outpost in the centre.")),
               "An isolated queen's pawn has no friendly pawn on adjacent files. Seek activity for its side and a stable blockade for the opponent."),
        Lesson("pawn-chains", "structures", "Pawn chains",
               "Identify the head and base of a pawn chain and prepare a timely break.",
               "Attacking the base can open lines, but the break may also expose your own king.", (
            ex("e4 e6 d4 d5 e5 c5 c3 Nc6 Nf3", "Qb6 Be2 cxd4", "...Qb6 pressures d4 at the base of White's chain. ...cxd4 challenges that base.", "Aim at the base of the pawn chain."),
            ex("e4 e6 d4 d5 e5 c5 c3 Nc6 Nf3 Qb6", "Be2 cxd4 cxd4", "Be2 develops before the centre opens. cxd4 restores the pawn chain's base after the exchange.", "Develop while preparing to answer the central capture.")),
               "Pawns in a chain protect one another diagonally. The base is often a target, and pawn breaks change the available files."),
        Lesson("hanging-pawns", "structures", "Hanging pawns",
               "Balance the space from adjacent central pawns against the risk of becoming fixed targets.",
               "A pawn advance can create a passed pawn or leave a weak square behind.", (
            ex("fen:4r1k1/pp3ppp/2n5/2pp4/8/2N1PN2/PP3PPP/2R3K1 b - - 0 1", "d4 exd4 cxd4", "...d4 gains space, but exchanges change the pawn structure. Compare the open files and remaining targets.", "Consider advancing the d-pawn."),
            ex("fen:6k1/pp3ppp/8/2pp4/8/2P2N2/PP3PPP/4R1K1 b - - 0 1", "c4 Ne5 f6", "...c4 gains space. Ne5 occupies a central square, and ...f6 challenges the knight.", "Advance the c-pawn and watch the square it leaves.")),
               "Hanging c- and d-pawns can control useful central squares. Decide whether to advance one pawn or keep the pair mobile."),
        Lesson("passed-pawns", "structures", "Passed pawns and levers",
               "Create and support a passed pawn by calculating exchanges and king activity.",
               "A passed pawn still needs support. Count the opponent's tempi before pushing.", (
            ex("fen:8/5k2/8/2P5/5K2/8/6p1/8 w - - 0 1", "c6 g1=Q c7", "c6 starts a race, but ...g1=Q shows why promotion threats must be counted before pushing.", "Calculate both promotion races."),
            ex("fen:8/3k4/4p3/3P4/4K3/8/8/8 w - - 0 1", "dxe6+ Kxe6 Kf4", "The exchange removes the opposing pawn. Kf4 improves the king while respecting the enemy king's squares.", "Look at the exchange that removes the blocking pawn.")),
               "A passed pawn has no opposing pawn able to stop it from its own or adjacent files. Use pawn levers and king support to create one."),
    )
