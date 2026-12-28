"""Teaching notes for comparing the two reference lines in each position."""

COMPARISONS = {
    "An open Italian centre": (
        "a4 gains queenside space and limits a possible ...b5 expansion. White can prepare c3 and a central break.",
        "c3 prepares d4 directly. Compare the timing of the break with the queenside space gained by a4."),
    "A Sicilian pawn chain": (
        "f3 supports e4 before the knight occupies d5. After the exchange on d5, the e-pawn can recapture.",
        "Qd2 develops the queen and prepares a similar setup. Compare the extra tempo with the immediate support from f3."),
    "King and pawn opposition": (
        "Kd5 challenges the d6 pawn. After ...dxe5, Kxe5 removes Black's pawn too, leaving bare kings.",
        "Ke4 allows ...Ke6, and the pawns can be exchanged on d6. The side to move matters in this ending."),
    "The knight takes on e4": (
        "d4 challenges the centre immediately. After ...b5, Bb3 preserves the bishop before White exchanges on e5.",
        "Re1 puts the rook behind the e-file. Compare pressure on the knight with the immediate central challenge from d4."),
    "The exposed f-pawn": (
        "Qxf7 is checkmate. The bishop on c4 protects the queen on f7, and the king has no legal escape.",
        "Qd1 retreats the queen and gives up the immediate mate. Check forcing moves before spending a tempo retreating."),
    "A central counterattack": (
        "d4 attacks the knight on e5. After ...Nxd4, c3 challenges it again and prepares to regain central control.",
        "Nxf7 gives check, but ...Kxf7 draws the king toward the centre. Calculate the checks after Qf3 before judging the sacrifice."),
    "Queen's Gambit structure": (
        "Bd3 develops the bishop and prepares castling. After ...h6, Bh4 keeps the bishop and its pressure on f6.",
        "Qc2 supports the centre and prepares development. Compare the queen's placement with developing the bishop first."),
    "The Caro-Kann centre": (
        "Be3 develops the bishop. After ...cxd4, Nxd4 restores central presence and White can castle.",
        "O-O secures the king immediately. Compare this with developing the bishop before resolving the central tension."),
    "French pawn chain": (
        "Nf3 develops the knight and supports the centre. Be3 can follow before White resolves the tension on c5.",
        "Be3 develops the bishop first. After ...cxd4 and Qxd4, consider whether the queen can be attacked with tempo."),
    "A central exchange": (
        "d4 attacks the knight on e5. After ...Ng6, Nc3 develops while keeping the central pawn in place.",
        "Nc3 develops and attacks e5 too. Compare the move order and the pressure from ...Bb4 in both lines."),
    "An apparent pin": (
        "Nxe5 breaks the apparent pin with a central capture. After ...dxe5, Qxg4 removes the bishop that attacked the queen.",
        "d4 challenges the centre more quietly. Check the exchanges on f3 before deciding whether the bishop remains a target."),
    "The queenside pawn offer": (
        "c3 attacks the bishop on b4. After ...Ba5 and d4, White challenges the centre and can use Qb3 to pressure the queenside.",
        "O-O secures the king first. Compare the time given to Black to retreat the bishop with the immediate tempo gained by c3."),
    "A bishop exchange": (
        "...exd4 changes the centre. Re1 activates the rook, while ...Bg4 and e5 lead to another central exchange.",
        "...Bg4 develops with a pin of the f3 knight to the queen. After dxe5 and the queen trade, compare the resulting pawn structure."),
    "Opposite-side castling plans": (
        "g4 starts the kingside pawn advance. After ...h6 and h4, White must still check the safety of the king on c1.",
        "Kb1 first moves the king off the c-file. Compare this defensive tempo with starting the pawn attack immediately."),
    "A queen offer in the Opera Game": (
        "Qb8+ offers the queen to the knight. After ...Nxb8, Rd8 is mate because the rook controls the eighth rank.",
        "Qb7 keeps the queen but allows Black time to defend. Compare the forcing mating line with this slower continuation."),
    "An active rook ending": (
        "Rxd1 exchanges rooks. White can then activate the king and rook against the remaining pawns.",
        "Rc4 keeps both rooks on the board. Compare the activity of Black's rook with the simpler ending after the exchange."),
    "A king escorts a pawn": (
        "e8=Q promotes immediately. After ...Kh6, Qg6 is mate with the white king supporting the queen.",
        "e8=R also allows a mating finish in this line. Verify the king's escape squares before considering an underpromotion."),
    "A central break in the King's Indian": (
        "O-O secures the king. After ...exd4 and Nxd4, White recaptures centrally and develops Be3.",
        "Be3 develops before castling. Compare the position after ...Ng4 and ...f6, which changes the pressure on the bishop."),
}
