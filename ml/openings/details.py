"""Opening-specific plans, comparisons and opponent responses."""
# Structure, plan, comparison, variations, unseen challenge lines.
DETAILS = {
 "italian": ("White builds a centre with e4 and d3 while Black often mirrors it.",
  "Castle, prepare Re1 and consider a central break when ready.",
  "Unlike the Ruy Lopez, Bc4 targets f7 directly and leaves the c6 knight unpinned.",
  ("e4 e5 Nf3 Nc6 Bc4 Nf6 d3 Bc5 O-O d6", "e4 e5 Nf3 Nc6 Bc4 Bc5 b4 Bxb4 c3 Ba5"),
  ("e4 e5 Nf3 Nc6 Bc4 Nf6 d3 Bc5 c3 d6",)),
 "ruy": ("The e4 and e5 pawns anchor the centre while the bishop pressures c6.",
  "Castle and prepare c3 and d4, or reposition the knight before opening the centre.",
  "The Italian bishop targets f7; the Spanish bishop attacks the knight supporting e5.",
  ("e4 e5 Nf3 Nc6 Bb5 Nf6 O-O Nxe4 d4 Be7", "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1"),
  ("e4 e5 Nf3 Nc6 Bb5 a6 Bxc6 dxc6 O-O",)),
 "scotch": ("The central pawns exchange early, leaving open lines for the pieces.",
  "Develop quickly, protect the centre and use the open files.",
  "The Italian keeps more central tension; the Scotch opens the centre immediately.",
  ("e4 e5 Nf3 Nc6 d4 exd4 Nxd4 Bc5 Be3 Qf6", "e4 e5 Nf3 Nc6 d4 exd4 Nxd4 Nf6 Nxc6 bxc6 e5"),
  ("e4 e5 Nf3 Nc6 d4 exd4 Nxd4 Qh4 Nc3",)),
 "vienna": ("The c3 knight supports e4 and allows White to consider f4.",
  "Develop the kingside safely and watch the central break ...d5.",
  "The King's Gambit offers a pawn immediately; the Vienna first develops Nc3.",
  ("e4 e5 Nc3 Nf6 f4 d5 d3 Bb4", "e4 e5 Nc3 Nc6 g3 Nf6 Bg2 Bc5"),
  ("e4 e5 Nc3 Nf6 f4 exf4 e5 Ng8",)),
 "queens": ("White offers the c-pawn against Black's d5 centre.",
  "Develop the minor pieces, recover a pawn if needed and prepare e4.",
  "The London usually develops Bf4 early; the Queen's Gambit challenges d5 with c4.",
  ("d4 d5 c4 dxc4 Nf3 Nf6 e3 e6 Bxc4", "d4 d5 c4 c6 Nf3 Nf6 Nc3 dxc4 a4"),
  ("d4 d5 c4 e6 Nc3 c5 cxd5 exd5",)),
 "london": ("The d4 and e3 pawns support a compact centre with Bf4 outside it.",
  "Develop Nf3 and c3, then consider e4 when it is safe.",
  "The Queen's Gambit challenges the centre with c4; the London develops Bf4 first.",
  ("d4 d5 Bf4 Nf6 e3 c5 c3 Nc6 Nf3", "d4 Nf6 Nf3 d5 Bf4 c5 e3 Nc6"),
  ("d4 d5 Nf3 c5 Bf4 Nc6 e3",)),
 "sicilian": ("Black's c-pawn trades for White's d-pawn, creating an asymmetric centre.",
  "Develop toward the centre and use the half-open c-file.",
  "Unlike 1...e5, the Sicilian attacks d4 from the flank.",
  ("e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nc6 Nc3", "e4 c5 Nc3 Nc6 f4 g6 Nf3 Bg7"),
  ("e4 c5 Nf3 Nc6 d4 cxd4 Nxd4",)),
 "french": ("The e6-d5 chain supports Black's centre against White's e5 pawn.",
  "Attack the base d4 with ...c5 and develop the light bishop carefully.",
  "The Caro-Kann supports d5 with c6; the French uses e6 and often locks in the bishop.",
  ("e4 e6 d4 d5 Nc3 Nf6 Bg5 Be7", "e4 e6 d4 d5 exd5 exd5 Nf3 Nf6"),
  ("e4 e6 d4 d5 e5 c5 Nf3 Nc6",)),
 "caro": ("Black supports d5 with c6 and can develop the bishop before ...e6.",
  "Challenge the centre, develop the bishop and castle.",
  "The French plays ...e6 early; the Caro-Kann keeps the light bishop free.",
  ("e4 c6 d4 d5 exd5 cxd5 Bd3 Nc6", "e4 c6 d4 d5 e5 Bf5 Nf3 e6"),
  ("e4 c6 d4 d5 Nc3 dxe4 Nxe4 Nd7",)),
 "slav": ("Black's c6-d5 chain supports the centre while the bishop remains free.",
  "Develop Bf5 when safe and watch the timing of ...dxc4.",
  "The Queen's Gambit Declined uses ...e6; the Slav keeps the c8 bishop active.",
  ("d4 d5 c4 c6 Nf3 Nf6 e3 Bf5 Nc3 e6", "d4 d5 c4 c6 Nc3 Nf6 Nf3 dxc4 a4"),
  ("d4 d5 c4 c6 e3 Nf6 Nf3 Bf5",)),
 "scandinavian": ("Black trades the d-pawn for White's e-pawn and occupies the centre.",
  "Move the queen safely, develop the minor pieces and contest d4.",
  "The French and Caro-Kann prepare ...d5; the Scandinavian plays it immediately.",
  ("e4 d5 exd5 Qxd5 Nc3 Qd8 d4 Nf6", "e4 d5 exd5 Nf6 d4 Nxd5 Nf3"),
  ("e4 d5 exd5 Qxd5 Nc3 Qd6 d4 Nf6",)),
 "kings": ("Black fianchettoes the bishop and allows White to build a broad centre.",
  "Castle and prepare ...e5 or ...c5 to challenge the centre.",
  "The Slav occupies d5 early; the King's Indian attacks the centre from the flank.",
  ("d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 Nf3 O-O Be2 e5", "d4 Nf6 c4 g6 Nf3 Bg7 g3 O-O"),
  ("d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 f3 O-O",)),
}

# Additional unseen positions for the challenge stage.
for _id, _lines in {
    "italian": ("e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Na5 Bb5+ c6",
                "e4 e5 Nf3 Nc6 Bc4 Nf6 d4 exd4 O-O Nxe4 Re1 d5"),
    "caro": ("e4 c6 d4 d5 Nc3 dxe4 Nxe4 Nf6 Nxf6+ exf6",
             "e4 c6 d4 d5 e5 Bf5 Nc3 e6 g4 Bg6 h4 h5"),
}.items():
    _entry = DETAILS[_id]
    DETAILS[_id] = (*_entry[:4], _entry[4] + _lines)

# Gambit branches within the parent opening courses.
for _id, _line in {
    "scotch": "e4 e5 Nf3 Nc6 d4 exd4 Bc4 Nf6 e5 d5 Bb5",
    "vienna": "e4 e5 Nc3 Nf6 f4 exf4 e5 Ng8 Nf3",
}.items():
    _entry = DETAILS[_id]
    DETAILS[_id] = (*_entry[:3], _entry[3] + (_line,), _entry[4])

GAMBIT_NOTES = {
    "scotch": "The Scotch Gambit offers the d4 pawn to develop Bc4 quickly. White targets f7 and prepares central play; Black can return material with ...d5 to challenge the bishop.",
    "vienna": "The Vienna Gambit uses Nc3 and f4 to challenge e5. After ...exf4, e5 can attack the f6 knight. Black can instead counter in the centre with ...d5.",
}

for _id, _lines in {
    "scotch": ("e4 e5 Nf3 Nc6 d4 exd4 Nxd4 Bc5 Be3 Qf6 c3 Nge7",
               "e4 e5 Nf3 Nc6 d4 exd4 Nxd4 Nf6 Nxc6 bxc6 e5 Qe7 Qe2 Nd5"),
    "vienna": ("e4 e5 Nc3 Nf6 f4 exf4 Nf3 d5 exd5 Nxd5 Nxd5",
               "e4 e5 Nc3 Nc6 g3 Nf6 Bg2 Bc5 d3 d6 f4"),
    "slav": ("d4 d5 c4 c6 Nf3 Nf6 Nc3 dxc4 a4 Bf5 e3 e6 Bxc4",
             "d4 d5 c4 c6 Nc3 Nf6 e3 e6 Nf3 Nbd7 Bd3 dxc4 Bxc4"),
    "scandinavian": ("e4 d5 exd5 Qxd5 Nc3 Qa5 d4 Nf6 Nf3 c6 Bc4 Bf5",
                     "e4 d5 exd5 Nf6 d4 Nxd5 Nf3 Bg4 Be2 Nc6 O-O"),
    "ruy": ("e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5 Bb3 d6 c3",
            "e4 e5 Nf3 Nc6 Bb5 Nf6 O-O Nxe4 d4 Be7 Re1 d5"),
    "sicilian": ("e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6 Be3 e5 Nb3",
                 "e4 c5 Nc3 Nc6 f4 g6 Nf3 Bg7 Bb5 Nd4 O-O"),
    "french": ("e4 e6 d4 d5 e5 c5 c3 Nc6 Nf3 Qb6 a3 Nh6",
               "e4 e6 d4 d5 Nc3 Nf6 Bg5 Be7 e5 Nfd7 Bxe7 Qxe7"),
    "queens": ("d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O Nf3 h6 Bh4 b6",
               "d4 d5 c4 dxc4 Nf3 Nf6 e3 e6 Bxc4 c5 O-O"),
    "london": ("d4 d5 Nf3 Nf6 Bf4 e6 e3 Be7 c3 O-O h3 c5 Nbd2",
               "d4 Nf6 Nf3 d5 Bf4 e6 e3 Be7 c3 O-O Nbd2 c5"),
    "kings": ("d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 Nf3 O-O Be2 e5 O-O",
              "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 f3 O-O Be3 e5 d5"),
}.items():
    _entry = DETAILS[_id]
    DETAILS[_id] = (*_entry[:4], _entry[4] + _lines)

from ml.openings.extra import DETAILS as EXTRA_DETAILS
DETAILS.update(EXTRA_DETAILS)
# The same branches are available within their parent Italian course.
_entry = DETAILS["italian"]
DETAILS["italian"] = (*_entry[:3], _entry[3] + (
    "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Na5 Bb5+ c6",
    "e4 e5 Nf3 Nc6 Bc4 Bc5 O-O Nf6 d4 exd4 e5 d5",
    "e4 e5 Nf3 Nc6 Bc4 f5 d3 fxe4 dxe4 Nf6"), _entry[4])
GAMBIT_NOTES.update({
 "deutz": "The Deutz offers central tension after castling. Following ...exd4, e5 attacks the knight and ...d5 counterattacks the bishop. The resulting Max Lange positions require calculation.",
 "rousseau": "The Rousseau offers the f-pawn to challenge e4. White can decline or open the centre; check king safety and development before accepting complications.",
})

from ml.openings.extra import BRANCHES
for _id, _branches in BRANCHES.items():
    _entry = DETAILS[_id]
    DETAILS[_id] = (*_entry[:3], _entry[3] + tuple(b[1] for b in _branches), _entry[4])

from ml.openings.extra import TACTICAL_BRANCHES
for _id, _branches in TACTICAL_BRANCHES.items():
    _entry = DETAILS[_id]
    DETAILS[_id] = (*_entry[:3], _entry[3] + tuple(b[1] for b in _branches), _entry[4])

DETAILS["reti"] = (
    "Nf3 develops the king's knight and controls e5 and d4 without committing a central pawn.",
    "Against ...d5, c4 challenges the centre. A kingside fianchetto supports the centre from a distance and prepares castling.",
    "The move 1.Nf3 can transpose to queen's pawn or English positions. The Réti setup often adds c4 and g3.",
    ("Nf3 d5 c4 c6 g3 Nf6 Bg2",
     "Nf3 Nf6 g3 g6 Bg2 Bg7 O-O O-O d3 d5",
     "Nf3 c5 c4 Nc6 Nc3 g6 g3 Bg7 Bg2"),
    ("Nf3 d5 c4 dxc4 Qa4+ Bd7",
     "Nf3 d5 b3 c5 Bb2 Nc6 e3"))
