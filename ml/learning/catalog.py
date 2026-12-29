"""Authored, replayable studies for gambits, traps and middlegame plans."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Example:
    setup: str
    line: str
    explanation: str
    hint: str


@dataclass(frozen=True)
class Lesson:
    id: str
    category: str
    title: str
    idea: str
    caution: str
    examples: tuple[Example, Example]
    theory: str = ""
    track: str = "play"


def ex(setup, line, explanation, hint):
    return Example(setup, line, explanation, hint)


LESSONS = (
    Lesson("kings-gambit", "gambits", "King's Gambit", "Trade a kingside pawn for rapid development and central play.",
           "The open king can become a target. Check forcing replies before pushing more pawns.", (
        ex("e4 e5 f4 exf4", "Nf3 g5 h4", "Nf3 develops and challenges the centre. After ...g5, h4 attacks the pawn chain.", "Develop a piece toward the centre."),
        ex("e4 e5 f4 Bc5", "Nf3 d6 c3", "Against the declined gambit, Nf3 develops without chasing the pawn. c3 prepares d4.", "Develop before trying to recover the pawn."))),
    Lesson("queens-gambit", "gambits", "Queen's Gambit", "Offer the c-pawn to challenge Black's centre and build a broad pawn presence.",
           "The c-pawn is often recoverable. Avoid weakening the centre just to get it back immediately.", (
        ex("d4 d5 c4 dxc4", "e3 b5 a4", "e3 opens the bishop and prepares to recover c4. If Black holds the pawn with ...b5, a4 challenges the chain.", "Prepare to recover the c-pawn while developing."),
        ex("d4 d5 c4 e6 Nc3 Nf6", "Bg5 Be7 e3", "Bg5 develops with pressure on the knight and queen diagonal. e3 supports d4 and opens the other bishop.", "Develop a bishop with pressure on the centre."))),
    Lesson("evans-gambit", "gambits", "Evans Gambit", "Offer the b-pawn to gain time against the bishop and establish a centre.",
           "The compensation depends on activity. Avoid spending tempi trying to recover every pawn.", (
        ex("e4 e5 Nf3 Nc6 Bc4 Bc5 b4 Bxb4", "c3 Ba5 d4", "c3 attacks the bishop and prepares d4. The central advance opens lines for the pieces.", "Use the c-pawn to gain time against the bishop."),
        ex("e4 e5 Nf3 Nc6 Bc4 Bc5 b4 Bb6", "a4 a6 a5", "a4 gains space and prepares a5, which attacks the bishop on b6.", "Look for a pawn advance that can attack the bishop."))),
    Lesson("benko-gambit", "gambits", "Benko Gambit", "Black offers queenside pawns for open files and long-term pressure.",
           "The compensation is positional and can last many moves. Count the open files before accepting.", (
        ex("d4 Nf6 c4 c5 d5 b5 cxb5 a6", "bxa6 Bxa6 Nc3", "Accepting opens the a- and b-files for Black's rooks. Nc3 develops while White prepares to meet that pressure.", "Consider accepting on a6 and watch the open files."),
        ex("d4 Nf6 c4 c5 d5 b5 Nf3", "bxc4 e4 d6", "Black can capture on c4 when White declines. ...d6 supports the centre while Black develops.", "Find the central pawn Black can capture."))),
    Lesson("scholars-mate", "traps", "Stopping Scholar's Mate", "Recognise the queen-and-bishop attack on f7 and defend with development.",
           "A direct threat can hide a slow opening. Defend f7 without losing sight of development.", (
        ex("e4 e5 Qh5 Nc6 Bc4", "g6 Qf3 Nf6", "...g6 attacks the queen, and ...Nf6 blocks the queen's route to f7 while developing.", "Attack the queen and cover f7."),
        ex("e4 e5 Bc4 Nc6 Qf3", "Nf6 d3 d6", "...Nf6 blocks the queen's attack on f7 and develops a knight. ...d6 supports the centre.", "Develop a knight to interrupt the attack on f7."))),
    Lesson("legals-mate", "traps", "Légal's Mate", "See why taking an apparently free queen can allow a coordinated mate.",
           "The trap depends on the king's escape squares. Check the whole forcing line before sacrificing a queen.", (
        ex("e4 e5 Nf3 d6 Bc4 Bg4 Nc3 g6", "Nxe5 Bxd1 Bxf7+ Ke7 Nd5#", "Nxe5 uncovers the bishop's attack on d1. After ...Bxd1, Bxf7+ and Nd5# coordinate the minor pieces.", "Look for a forcing knight move that uncovers the bishop."),
        ex("e4 e5 Nf3 d6 Bc4 Bg4 Nc3 Bh5", "Nxe5 Bxd1 Bxf7+ Ke7 Nd5#", "The bishop on h5 can take the queen after Nxe5. The checks on f7 and d5 complete the mating pattern.", "Calculate the checks after the queen is taken."))),
    Lesson("fried-liver", "traps", "Fried Liver Attack", "Understand the attack on f7 and the defensive choices before it lands.",
           "The knight sacrifice is only sound in specific positions. Examine Black's king moves and alternatives.", (
        ex("e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Nxd5", "Nxf7 Kxf7 Qf3+ Ke6 Nc3", "Nxf7 exposes the king. Qf3+ brings the queen into the attack, and Nc3 develops with pressure on d5.", "Look for the knight capture on f7."),
        ex("e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5", "Na5 Bb5+ c6", "...Na5 attacks the bishop instead of allowing the familiar sacrifice. ...c6 blocks the check and challenges the bishop.", "Find a knight move that attacks the bishop."))),
    Lesson("elephant-trap", "traps", "Elephant Trap", "Recognise the checking intermezzo after a queen capture in the Queen's Gambit.",
           "A queen capture can be poisoned. Calculate checks before counting the material on the board.", (
        ex("d4 d5 c4 e6 Nc3 Nf6 Bg5 Nbd7 cxd5 exd5 Nxd5 Nxd5 Bxd8", "Bb4+ Qd2 Bxd2+ Kxd2 Kxd8", "...Bb4+ forces a response before Black recovers the bishop on d8. The intermediate check changes the material count.", "Look for a check before recapturing."),
        ex("d4 d5 c4 e6 Nc3 Nf6 Bg5 Nbd7 cxd5 exd5", "Nf3 Be7 e3", "Nf3 develops and avoids the tempting knight capture on d5. e3 supports the centre after ...Be7.", "Develop the other knight without taking on d5."))),
    Lesson("pawn-breaks", "midgame", "Pawn breaks", "Use pawn breaks to change a locked centre and activate pieces.",
           "A break changes which files and diagonals open. Calculate captures before committing.", (
        ex("fen:r1bq1rk1/pp2bppp/2n1pn2/2pp4/2P1P3/2NB1N2/PP3PPP/R1BQR1K1 w - - 0 1", "exd5 exd5", "exd5 challenges the centre. After ...exd5, the e-file opens for the rook.", "Consider the e-pawn break."),
        ex("fen:r2q1rk1/pp2bppp/2n1pn2/2pp4/3P4/2P1PN2/PP3PPP/R1BQ1RK1 w - - 0 1", "dxc5 Bxc5 e4", "dxc5 removes a central pawn. After ...Bxc5, e4 challenges the remaining centre.", "Exchange the d-pawn on c5 before advancing e4."))),
    Lesson("open-files", "midgame", "Rooks and open files", "Place rooks on open or half-open files and evaluate exchanges there.",
           "An open file is useful when it offers an entry square or a target.", (
        ex("fen:r3r1k1/pp3ppp/2p2n2/3p4/3P4/5N2/PP3PPP/R3R1K1 w - - 0 1", "Rac1 Re7 Rc5", "Rac1 uses the half-open c-file to pressure c6. Rc5 can increase that pressure.", "Bring the a-rook to the c-file."),
        ex("fen:2r1r1k1/pp3ppp/2n5/3p4/3P4/2P2N2/PP3PPP/R3R1K1 w - - 0 1", "Rxe8+ Rxe8 Rac1", "Exchanging on e8 removes an active rook. Rac1 then places the remaining rook on the c-file.", "Check the exchange on the e-file."))),
    Lesson("outposts", "midgame", "Knight outposts", "Use a supported square to establish a knight that pawns cannot easily chase.",
           "An outpost matters when the knight has useful targets and can stay supported.", (
        ex("fen:r5k1/pp3ppp/2p2n2/3p4/3P4/2P2N2/PP3PPP/4R1K1 w - - 0 1", "Ne5 Nd7 f4", "Ne5 occupies a square supported by d4. f4 reinforces the knight after ...Nd7.", "Look for the square supported by the d-pawn."),
        ex("fen:6k1/pp3ppp/2p2n2/3p4/3P4/2P2N2/PP3PPP/R5K1 b - - 0 1", "Ne4 Ne5 f6", "...Ne4 uses support from d5. ...f6 challenges White's knight on e5.", "Find the black knight's pawn-supported square."))),
    Lesson("bishop-activity", "midgame", "Good and bad bishops", "Compare a bishop's scope with the pawn structure and find an active diagonal.",
           "A bishop on the same colour as its pawns can be restricted. Look for a route outside the chain.", (
        ex("fen:6k1/pp3ppp/2p5/3p4/3P4/2P5/PP3PPP/2B3K1 w - - 0 1", "Bf4 Kf8 Be5", "Bf4 develops outside the pawn chain. Be5 then occupies a central diagonal.", "Find a diagonal outside the pawn chain."),
        ex("fen:6k1/pp3ppp/2p5/3p4/3P4/4P3/PP3PPP/2B3K1 w - - 0 1", "Bd2 Kf8 Ba5", "Bd2 gives the bishop a route to a5, where it can work outside the e3 pawn's diagonal.", "Find a route from c1 to the queenside."))),
    Lesson("prophylaxis", "midgame", "Prophylaxis", "Anticipate the opponent's useful threats before choosing your own plan.",
           "A preventive move costs a tempo. Play it when it addresses a real idea.", (
        ex("fen:r1bq1rk1/pp2bppp/2n1pn2/2pp4/3P4/2P1PN2/PP1NBPPP/R1BQ1RK1 w - - 0 1", "a3 Re8 b4", "a3 covers b4 and prepares queenside space. After ...Re8, b4 challenges c5.", "Cover b4 before expanding."),
        ex("fen:r2q1rk1/pp2bppp/2n1pn2/3p4/2PP4/2N1PN2/PP3PPP/R1BQ1RK1 w - - 0 1", "h3 Re8 b3", "h3 controls g4 and gives the king breathing room. b3 then supports c4.", "Prevent the knight from using g4."))),
    Lesson("exchange-decisions", "midgame", "Favourable exchanges", "Judge trades by the activity and pawn structure that remain.",
           "Equal material does not imply an equal position. Compare the pieces that will be left.", (
        ex("fen:r2r2k1/pp3ppp/8/8/8/8/PP3PPP/R2R2K1 w - - 0 1", "Rxd8+ Rxd8 Rd1", "The rook exchange removes the active d8 rook. Rd1 challenges the remaining rook on the open file.", "Calculate the exchange on d8."),
        ex("fen:4r1k1/pp3ppp/5n2/3p4/3P4/2N2N2/PP3PPP/4R1K1 w - - 0 1", "Rxe8+ Nxe8 Ne5", "Trading rooks leaves the minor pieces. Ne5 uses the d4 pawn's support in the simpler position.", "Consider the rook exchange and the resulting knight square."))),
    Lesson("king-safety", "midgame", "King safety and attacking lines", "Coordinate pieces around an exposed king while checking defensive resources.",
           "A pawn push can open your own king too. Look for checks and counterplay first.", (
        ex("fen:rnb2rk1/pp2qp2/2p1pn1p/4N1p1/2BP3B/2Q3R1/PPP2P1P/2KR4 w - - 0 17", "Bxg5 hxg5 Rxg5+ Kh8 Qh3+", "Bxg5 offers the bishop. If ...hxg5, Rxg5+ opens the g-file and Qh3+ joins the attack.", "Look for a forcing way to open the g-file."),
        ex("fen:6k1/5ppp/8/8/8/8/5PPP/3Q2K1 w - - 0 1", "Qd8#", "Qd8# uses the back rank while Black's pawns restrict the king's escape.", "Look for a queen check on the back rank."))),
)

LESSONS += (
    Lesson("scotch-gambit", "gambits", "Scotch Gambit",
           "Develop the bishop instead of immediately recovering the d4 pawn.",
           "Black can return the pawn to challenge the centre. Do not assume the attack is automatic.", (
        ex("e4 e5 Nf3 Nc6 d4 exd4 Bc4 Nf6", "e5 d5 Bb5", "e5 gains space with tempo on the knight. ...d5 challenges the bishop and centre; Bb5 keeps development going.", "Look for a central pawn advance that attacks the knight."),
        ex("e4 e5 Nf3 Nc6 d4 exd4 Bc4 Bc5", "c3 dxc3 Nxc3", "c3 challenges the extra pawn. After ...dxc3, Nxc3 develops a knight and restores material.", "Use the c-pawn to challenge the centre."))),
    Lesson("vienna-gambit", "gambits", "Vienna Gambit",
           "After Nc3, offer the f-pawn to gain space and threaten a central advance.",
           "Black can counter in the centre with ...d5. Calculate before advancing the e-pawn.", (
        ex("e4 e5 Nc3 Nf6 f4 exf4", "e5 Ng8 Nf3", "e5 attacks the knight and gains space. Nf3 develops after the knight retreats.", "Look for the pawn advance that attacks the knight."),
        ex("e4 e5 Nc3 Nf6 f4 d5", "fxe5 Nxe4 Nf3", "The central exchange opens lines. Nf3 develops while Black's knight on e4 must be watched.", "Consider the capture in the centre."))),
    Lesson("danish-gambit", "gambits", "Danish Gambit",
           "Offer central pawns to open diagonals for both bishops.",
           "The bishops need open diagonals and time. Black can decline or return material to finish development.", (
        ex("e4 e5 d4 exd4 c3 dxc3", "Nxc3 Nc6 Bc4", "Nxc3 develops while opening the bishop's diagonal. Bc4 points at f7.", "Recover on c3 with a developing piece."),
        ex("e4 e5 d4 exd4 c3 dxc3 Nxc3 Nc6 Nf3", "Bb4 Bc4 Nf6", "Black develops with pressure on e4. Bc4 adds activity and ...Nf6 challenges the centre.", "Find a developing move that pressures e4."))),
    Lesson("smith-morra", "gambits", "Smith-Morra Gambit",
           "Offer the c-pawn against the Sicilian for rapid development and open lines.",
           "The extra pawn can matter if the initiative fades. Keep development and king safety ahead of speculative attacks.", (
        ex("e4 c5 d4 cxd4 c3 dxc3", "Nxc3 Nc6 Nf3", "Nxc3 restores a piece to play and clears the queen's diagonal. Nf3 develops toward the centre.", "Recapture on c3 with a knight."),
        ex("e4 c5 d4 cxd4 c3 dxc3 Nxc3 Nc6", "Nf3 d6 Bc4", "Nf3 and Bc4 develop quickly, targeting the centre and f7 after ...d6.", "Develop a knight before placing the bishop."))),
    Lesson("albin-gambit", "gambits", "Albin Countergambit",
           "Black offers a pawn to establish an advanced d4 pawn and disrupt White's development.",
           "The advanced pawn can become weak. White can restrain it and develop calmly.", (
        ex("d4 d5 c4 e5 dxe5", "d4 Nf3 Nc6", "...d4 gains space and cramps development. ...Nc6 supports the advanced pawn.", "Advance the d-pawn to gain space."),
        ex("d4 d5 c4 e5 dxe5 d4 Nf3 Nc6", "e3 Bb4+ Bd2", "e3 challenges the advanced pawn. ...Bb4+ develops with tempo, and Bd2 blocks the check.", "Challenge the d4 pawn with the e-pawn."))),
    Lesson("budapest-gambit", "gambits", "Budapest Gambit",
           "Black offers the e-pawn to attack the e5 pawn with a knight and gain active play.",
           "White can return the pawn or defend it. Black must develop rather than chase the pawn at any cost.", (
        ex("d4 Nf6 c4 e5 dxe5", "Ng4 Bf4 Nc6", "...Ng4 attacks e5. ...Nc6 adds pressure while developing a piece.", "Find the knight move that attacks e5."),
        ex("d4 Nf6 c4 e5 dxe5 Ng4", "Bf4 Nc6 Nf3", "Bf4 defends e5 while developing. Nf3 brings another piece toward the centre.", "Develop a bishop that can defend e5."))),
    Lesson("blackmar-diemer", "gambits", "Blackmar-Diemer Gambit",
           "Offer the f-pawn to open the f-file and accelerate kingside development.",
           "Black can decline the offer. An exposed white king and lost pawn are real costs.", (
        ex("d4 d5 e4 dxe4 Nc3 Nf6 f3 exf3", "Nxf3 e6 Bd3", "Nxf3 opens the f-file and develops a knight. Bd3 aims toward h7 after ...e6.", "Recapture on f3 with a developing piece."),
        ex("d4 d5 e4 dxe4 Nc3 Nf6 f3", "Bf5 fxe4 Nxe4", "Black declines the offer with ...Bf5. After fxe4, ...Nxe4 returns the pawn and occupies the centre.", "Develop the bishop before resolving the centre."))),
    Lesson("danish-defence", "gambits", "Countering the Danish Gambit",
           "Choose whether to accept the offered pawns, decline with a central counter, or return material to finish development.",
           "A greedy defence can leave pieces undeveloped. Check whether opening lines helps the attacker.", (
        ex("e4 e5 d4 exd4 c3", "dxc3 Nxc3 Nc6", "Black accepts the second pawn. White recaptures with development, so Black should contest the centre without spending tempi trying to hold every pawn.", "Compare the material with White's development lead."),
        ex("e4 e5 d4 exd4 c3", "d5 exd5 Qxd5", "Black declines the second pawn and challenges the centre with ...d5. White can exchange, after which Black's queen recaptures and development matters more than pawn-counting.", "Challenge the centre before White opens the bishops.")), track="counter"),
    Lesson("fools-mate", "traps", "Fool's Mate",
           "Recognise the immediate queen check when the diagonal to the king opens.",
           "The shortest mate depends on extreme pawn moves. Check the king's diagonal before every pawn push.", (
        ex("f3 e5 g4", "Qh4#", "Qh4# reaches the exposed king along the h4-e1 diagonal.", "Look for a queen check on the exposed diagonal."),
        ex("f4 e5 g4", "Qh4#", "The f-pawn has moved and the g-pawn no longer covers h4. Qh4# exploits the exposed diagonal.", "Find the queen check on the exposed diagonal."))),
    Lesson("shilling", "traps", "Blackburne Shilling Trap",
           "See why grabbing an apparently free pawn can expose the king to queen checks.",
           "The setup is risky for Black against accurate play. White can decline the bait and develop.", (
        ex("e4 e5 Nf3 Nc6 Bc4 Nd4 Nxe5", "Qg5 Nxf7 Qxg2 Rf1 Qxe4+", "The queen attacks g2 and then checks on e4. The rook move blocks the g-file threat.", "Look for a queen move attacking g2."),
        ex("e4 e5 Nf3 Nc6 Bc4 Nd4", "O-O Nxf3+ Qxf3", "Castling protects the king. If ...Nxf3+, Qxf3 recaptures without taking the bait on e5.", "Protect the king instead of grabbing the pawn."))),
    Lesson("fishing-pole", "traps", "Fishing Pole Trap",
           "Spot the kingside attack that can follow a pawn capture on g4.",
           "White need not take the bait. Calculate the queen's route to h4 before opening the h-file.", (
        ex("e4 e5 Nf3 Nc6 Bb5 Nf6 O-O Ng4 h3 h5 hxg4", "hxg4 Ne1 Qh4", "...hxg4 opens the h-file. ...Qh4 brings the queen toward the castled king.", "Open the h-file by recapturing."),
        ex("e4 e5 Nf3 Nc6 Bb5 Nf6 O-O Ng4", "h3 h5 d3", "h3 questions the knight. d3 supports the centre without opening the h-file.", "Challenge the knight with the h-pawn."))),
    Lesson("back-rank", "traps", "Back-rank traps",
           "Check whether a rook or queen can mate a king boxed in by its own pawns.",
           "A safe escape square can prevent the tactic. Verify whether the checking piece can be captured.", (
        ex("fen:4r1k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1", "Rxe8#", "Rxe8# removes the defender and checks along the back rank. The pawns block the king's escape.", "Check the capture on e8."),
        ex("fen:6k1/5ppp/8/8/8/8/4RPPP/6K1 w - - 0 1", "Re8#", "Re8# uses the open e-file to reach the back rank.", "Bring the rook to the eighth rank."))),
    Lesson("knight-fork", "traps", "Knight fork traps",
           "Find forcing knight checks that attack another valuable piece.",
           "A fork only wins material if the knight survives and the opponent has no stronger reply.", (
        ex("fen:q3k3/8/8/3N4/8/8/8/6K1 w - - 0 1", "Nc7+", "Nc7+ attacks both the king on e8 and queen on a8. After the king responds, check the capture on a8.", "Look for a checking knight move."), 
        ex("fen:8/4k3/7q/8/3N4/8/8/6K1 w - - 0 1", "Nf5+", "Nf5+ checks the king on e7 and attacks the queen on h6.", "Find a knight check that also attacks h6."))),
    Lesson("skewer", "traps", "Rook skewers",
           "Use a check to move a king away from a valuable piece behind it.",
           "The king may escape with tempo or another piece may block. Check all legal replies.", (
        ex("fen:4q3/4k3/8/3R4/8/8/8/6K1 w - - 0 1", "Re5+ Kd7 Rxe8", "Re5+ drives the king away from the queen. Rxe8 then wins the queen.", "Check the king along the e-file."),
        ex("fen:q7/k7/8/1R6/8/8/8/6K1 w - - 0 1", "Ra5+ Kb7 Rxa8", "Ra5+ moves the king off the a-file, allowing Rxa8.", "Use a rook check to reveal the queen behind the king."))),
)

GAMBIT_THEORY = {
    "deutz-gambit-defence": "White's castling makes an open centre less dangerous for White. Compare the captures and calculate the central counter ...d5 after e5.",
    "rousseau-gambit-defence": "White can support or challenge the centre before deciding whether to take on f5. Opening the centre can expose Black's king.",
    "kings-gambit-defence": "Accepting draws White's f-pawn away from the centre. Declining preserves the structure and lets Black develop while contesting e4.",
    "queens-gambit-defence": "Taking c4 gives up the d5 centre temporarily. Declining with ...e6 keeps d5 supported and leaves the bishop's development to be resolved.",
    "evans-gambit-defence": "The b-pawn offer gains time against the bishop. Black can accept and retreat carefully or decline while preparing to challenge White's centre.",
    "benko-gambit-defence": "White can accept the queenside pawns or keep the structure closed. Compare the extra material with Black's lasting pressure on the open files.",
    "scotch-gambit-defence": "Black can develop with pressure on e4 or use a bishop check to gain time. The central pawn is less important than controlling White's development.",
    "vienna-gambit-defence": "After the f-pawn offer, compare taking it with the central counter ...d5. White's e5 advance can gain time against the knight.",
    "danish-defence": "Black can take the second pawn or challenge the centre with ...d5. Returning material can reduce the bishops' activity and finish development.",
    "smith-morra-defence": "Accepting gives Black material while White gains development and open files. A developing decline such as ...Nf6 avoids the immediate gambit.",
    "albin-gambit-defence": "White may accept the e-pawn or develop first. The advanced black d-pawn needs support, and its value depends on how easily White can challenge it.",
    "budapest-gambit-defence": "White can take e5 and meet the knight's attack or develop before capturing. The choice turns on how many tempi Black gains against the pawn.",
    "blackmar-diemer-defence": "Black can accept the e-pawn or support d5 with ...e6. White seeks open lines, so compare king safety and development after either choice.",
    "kings-gambit": "The offer draws Black's e-pawn away from the centre, giving White attacking chances and faster development. The price is a less sheltered king.",
    "queens-gambit": "The c-pawn challenges d5 and helps White build a centre. Black often returns the pawn because holding it can cost development.",
    "evans-gambit": "The b-pawn gains a tempo against the bishop. White uses that time to play c3 and d4 and open lines for the pieces.",
    "benko-gambit": "Black trades queenside pawns for open files and lasting pressure. Active rooks and a strong bishop can compensate for the material.",
    "scotch-gambit": "Bc4 brings a piece into play while the d4 pawn remains available. White aims for rapid development and central pressure.",
    "vienna-gambit": "Nc3 supports e4 before f4 challenges Black's centre. If Black accepts, e5 can gain a tempo on the knight.",
    "danish-gambit": "Opening the centre gives the bishops long diagonals and speeds development. White needs activity to justify any material sacrificed.",
    "smith-morra": "White gets open central files and easy development against the Sicilian. The initiative is strongest before Black consolidates the extra pawn.",
    "albin-gambit": "Black's advanced d-pawn takes space and can interfere with White's natural development. It can also become a target if unsupported.",
    "budapest-gambit": "The knight attacks e5 with tempo and gives Black active development. White can return the pawn to reduce Black's initiative.",
    "blackmar-diemer": "The f-file and active bishops can give White kingside chances. Black can decline and keep a safer position.",
}

from ml.learning.strategies import make_lessons

LESSONS += make_lessons(Lesson, ex)

# Each defence course is paired with a playing-the-gambit course above. The
# examples show accepted and declined/countering choices from the defender's
# point of view, with short replayable lines for the existing lesson player.
LESSONS += (
    Lesson("deutz-gambit-defence", "gambits", "Countering the Deutz Gambit",
           "Compare the central capture with the bishop capture after White castles and plays d4 in the Italian.",
           "White's castled king and active bishop make the open centre tactical. Calculate the forcing replies before choosing a capture.", (
        ex("e4 e5 Nf3 Nc6 Bc4 Bc5 O-O Nf6 d4", "exd4 e5 d5", "After ...exd4, e5 attacks the knight. The central counter ...d5 opens lines and needs concrete calculation.", "Compare the central counter after White attacks the knight."),
        ex("e4 e5 Nf3 Nc6 Bc4 Bc5 O-O Nf6 d4", "Bxd4 Nxd4 Nxd4", "Capturing with the bishop changes the exchange order. Check the resulting material and White's forcing replies before taking the knight.", "Compare the bishop capture with the pawn capture.")), track="counter"),
    Lesson("rousseau-gambit-defence", "gambits", "Countering the Rousseau Gambit",
           "Meet Black's early ...f5 with a central response and compare quiet development with an immediate challenge.",
           "The f-pawn advance exposes Black's king. Check the central captures and avoid assuming that every offered pawn is safe to take.", (
        ex("e4 e5 Nf3 Nc6 Bc4 f5", "d3 fxe4 dxe4", "d3 supports the centre. If Black captures on e4, the d-pawn recaptures and White can continue developing.", "Support the centre before resolving the pawn tension."),
        ex("e4 e5 Nf3 Nc6 Bc4 f5", "d4 fxe4 Nxe5", "d4 challenges the centre immediately. After ...fxe4, Nxe5 attacks central targets, but the open lines require calculation.", "Challenge the centre while checking the captures.")), track="counter"),
    Lesson("kings-gambit-defence", "gambits", "Countering the King's Gambit",
           "Compare accepting the f-pawn with declining it and meeting White's central build-up.",
           "Do not try to keep every pawn if it costs development or exposes your king.", (
        ex("e4 e5 f4", "exf4 Nf3 d6", "Accepting wins the f-pawn, but White develops with Nf3. Support e5 and be ready to return material rather than lose time defending f4.", "Take the pawn, then develop and support the centre."),
        ex("e4 e5 f4", "Bc5 Nf3 d6", "Declining with ...Bc5 develops the bishop and keeps the f-pawn structure intact. White prepares d4, so continue development while contesting the centre.", "Develop a bishop and keep control of the centre.")), track="counter"),
    Lesson("queens-gambit-defence", "gambits", "Countering the Queen's Gambit",
           "Compare the Queen's Gambit Accepted with the solid declined setup and learn when to return the c-pawn.",
           "Holding c4 at any cost can delay development and weaken the centre.", (
        ex("d4 d5 c4", "dxc4 e3 Nf6", "Accepting takes the c-pawn, but White can open the bishop's diagonal and prepare to recover it. Develop and avoid spending too many tempi trying to hold c4.", "Take the pawn, then develop rather than guarding it repeatedly."),
        ex("d4 d5 c4", "e6 Nc3 Nf6", "Declining with ...e6 supports d5 and keeps a solid centre. Develop the queenside knight and prepare to complete development before resolving the tension.", "Support d5 and develop a piece.")), track="counter"),
    Lesson("evans-gambit-defence", "gambits", "Countering the Evans Gambit",
           "Choose between accepting the b-pawn and declining while preserving the bishop and challenging White's centre.",
           "The pawn offer is designed to gain tempi. Avoid letting White build the centre with free attacks on your bishop.", (
        ex("e4 e5 Nf3 Nc6 Bc4 Bc5 b4", "Bxb4 c3 Ba5", "Accepting the b-pawn gives White time to play c3 and prepare d4. Retreat the bishop while contesting the centre; material is less urgent than avoiding a large White centre.", "Take the pawn, then move the bishop and challenge the centre."),
        ex("e4 e5 Nf3 Nc6 Bc4 Bc5 b4", "Bb6 a4 a6", "Declining with ...Bb6 keeps the bishop and avoids opening lines immediately. White can gain space with a4, so keep the bishop safe and prepare a useful retreat.", "Decline the pawn and keep the bishop out of danger.")), track="counter"),
    Lesson("benko-gambit-defence", "gambits", "Countering the Benko Gambit",
           "Compare accepting the queenside pawns with declining and limiting Black's open-file pressure.",
           "After accepting, Black's compensation comes from activity on the a- and b-files. Do not underestimate it while counting pawns.", (
        ex("d4 Nf6 c4 c5 d5 b5", "cxb5 a6 bxa6", "White accepts the pawn, but Black's ...a6 opens queenside files and offers active piece play. Decide whether the material is worth the lasting pressure on the a- and b-files.", "Before accepting, inspect which files Black will open."),
        ex("d4 Nf6 c4 c5 d5 b5", "Nf3 g6 e3", "White declines the immediate capture and develops. Black can fianchetto and continue queenside pressure, while White keeps the structure more closed for now.", "Develop first and limit the open-file targets.")), track="counter"),
    Lesson("scotch-gambit-defence", "gambits", "Countering the Scotch Gambit",
           "Meet the bishop's early pressure after the central exchange with accurate development and timely central counterplay.",
           "The extra pawn is less important than preventing White from opening lines with tempo.", (
        ex("e4 e5 Nf3 Nc6 d4 exd4 Bc4", "Nf6 e5 d5", "...Nf6 develops and challenges e4. If White advances e5, ...d5 counterattacks and contests the centre instead of passively guarding the extra pawn.", "Develop with a threat against the centre."),
        ex("e4 e5 Nf3 Nc6 d4 exd4 Bc4", "Bb4 c3 dxc3", "...Bb4 develops with pressure. If White plays c3, Black can capture on c3, then decide whether to hold the pawn or return it to finish development.", "Develop the bishop and watch how White challenges the centre.")), track="counter"),
    Lesson("vienna-gambit-defence", "gambits", "Countering the Vienna Gambit",
           "Compare accepting the f-pawn with the central counter ...d5 and learn how to handle White's space-gaining e5.",
           "Do not let a pawn capture pull your pieces away from the centre or leave the king behind in development.", (
        ex("e4 e5 Nc3 Nf6 f4", "exf4 Nf3 d5", "Accepting the f-pawn invites White to develop with Nf3. ...d5 is a central counter, so calculate the open lines instead of trying to hold the pawn automatically.", "Take the pawn, then challenge White's centre."),
        ex("e4 e5 Nc3 Nf6 f4", "d5 fxe5 Nxe4", "The central counter ...d5 challenges White before the attack develops. After fxe5, ...Nxe4 takes central space and asks White to prove the initiative.", "Challenge the centre before White consolidates e4.")), track="counter"),
    Lesson("smith-morra-defence", "gambits", "Countering the Smith-Morra Gambit",
           "Choose whether to accept the c-pawn or decline with central development against White's open lines.",
           "White's compensation is rapid development. Keep the king safe and return material if needed to complete development.", (
        ex("e4 c5 d4 cxd4 c3", "dxc3 Nxc3 Nc6", "Accepting gives Black an extra pawn, while White develops quickly with Nxc3. Bring pieces out and be prepared to return the pawn rather than lose time defending it.", "Take the pawn, then prioritize development."),
        ex("e4 c5 d4 cxd4 c3", "Nf6 e5 Nd5", "Declining with ...Nf6 develops and attacks e4. White may gain space with e5, so move the knight to a useful square and keep challenging the centre.", "Develop with pressure on e4.")), track="counter"),
    Lesson("albin-gambit-defence", "gambits", "Countering the Albin Countergambit",
           "Meet Black's advanced d-pawn by accepting and restraining it, or decline the offer and develop safely.",
           "The d-pawn gains space but can become a target. Avoid casual moves that let it cramp your pieces or support a kingside attack.", (
        ex("d4 d5 c4 e5", "dxe5 d4 Nf3", "White accepts the offered pawn, and Black advances ...d4 to gain space. Develop and prepare to challenge the advanced pawn rather than treating it as permanently secure.", "Accept the pawn, then develop against the advanced passer."),
        ex("d4 d5 c4 e5", "Nf3 e4 Ne5", "White declines the immediate capture and develops. If Black advances ...e4, Ne5 centralizes and prepares to challenge the pawn chain.", "Develop a knight before deciding whether to capture.")), track="counter"),
    Lesson("budapest-gambit-defence", "gambits", "Countering the Budapest Gambit",
           "After accepting e5, decide whether to hold it, return it for development, or use a central counter.",
           "The knight attack on e5 is the point of the gambit. Defend the pawn without allowing Black to gain several tempi.", (
        ex("d4 Nf6 c4 e5", "dxe5 Ng4 Bf4", "White accepts the pawn. Black attacks e5 with ...Ng4, so defend it with development and reassess whether holding the pawn is worth the time.", "Accept the pawn, then support it while developing."),
        ex("d4 Nf6 c4 e5", "Nf3 d6 dxe5", "White declines the immediate capture and develops. After ...d6 supports the centre, White can capture e5 with better development and fewer tempi spent defending it.", "Develop first, then reconsider the central pawn.")), track="counter"),
    Lesson("blackmar-diemer-defence", "gambits", "Countering the Blackmar-Diemer Gambit",
           "Compare accepting the e-pawn with declining it while developing and preserving a sound king position.",
           "White wants open lines and quick development. Avoid creating targets with unnecessary pawn grabs or weakening your king.", (
        ex("d4 d5 e4", "dxe4 Nc3 Nf6", "Accepting the e-pawn is the main response. White develops with Nc3 and gains time, so develop and be ready to return material if White's pieces become active.", "Take the pawn, then complete development."),
        ex("d4 d5 e4", "e6 Nc3 Nf6", "Declining with ...e6 supports d5 and keeps the centre sound. Develop while White has spent a tempo offering the pawn.", "Decline and keep a solid central structure.")), track="counter"),
)
LESSONS += (Lesson("exchange-workshop", "midgame", "Exchange decisions masterclass",
    "Decide when to trade, retreat, counterattack or keep tension across 24 practical positions.",
    "Calculate the resulting position and the opponent's forcing replies before committing.",
    (ex("fen:6k1/8/2p2n2/3p4/4PN2/8/8/6K1 w - - 0 1", "e5 Nd7",
        "The pawn advance attacks the knight.", "Look for a move that attacks f6."),
     ex("e4 e5 Nf3 Nc6 Bb5 a6 Bxc6", "dxc6 d4 exd4 Nxd4",
        "The d-pawn recapture opens the bishop's diagonal.", "Compare the two pawn recaptures."))),)
LESSONS += (Lesson("strong-moves-masterclass", "calculation", "Finding best and brilliant moves",
    "Build a repeatable calculation routine with candidate moves, quiet ideas, sacrifices and defensive tests.",
    "A brilliant label is not proof. Calculate the opponent's best defence and compare the final position.",
    (ex("e4 e5 Bc4 d6 Nf3 Bg4 Nc3 g6", "Nxe5 Bxd1 Bxf7+ Ke7 Nd5#",
        "The apparent pin can be challenged with a forcing mating idea.", "Calculate the checks after ...Bxd1."),
     ex("e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Nxd5", "Nxf7 Kxf7",
        "Nxf7 forks the queen and rook. Check the king's replies before judging the sacrifice.",
        "Look for a knight capture on f7."))),)
LESSONS += (Lesson("self-analysis-masterclass", "calculation", "Self-analysis masterclass",
    "Assess positions independently, calculate candidates and annotate your own games before checking a reference.",
    "Treat your first assessment as a hypothesis. Test it against the opponent's strongest reply.",
    (ex("e4 e5 Nf3 Nc6 Bc4 Bc5 d3 Nf6 O-O d6", "c3 O-O Re1",
        "Compare central plans and king safety before choosing a move.", "Assess development and central tension."),
     ex("e4 e5 Bc4 d6 Nf3 Bg4 Nc3 g6", "Nxe5 Bxd1 Bxf7+ Ke7 Nd5#",
        "Calculate the forcing sequence before evaluating the sacrifice.", "Look for checks."))),)
BY_ID = {lesson.id: lesson for lesson in LESSONS}
CATEGORIES = ("gambits", "traps", "midgame", "calculation", "defense", "structures")
