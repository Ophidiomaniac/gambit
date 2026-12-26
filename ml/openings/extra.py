"""Additional opening families and their original teaching material."""

# id, title, side, idea, main line
COURSES = (
 ("bishops", "Bishop's Opening", "white", "Develop the bishop to c4 before choosing a central setup.",
  "e4 e5 Bc4 Nf6 d3 Nc6 Nf3 Bc5 O-O d6"),
 ("two-knights", "Two Knights Defence", "black", "Develop the second knight and counter White's pressure on f7.",
  "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Na5 Bb5+ c6"),
 ("deutz", "Deutz Gambit", "white", "Castle and challenge the centre with d4 in the Italian Game.",
  "e4 e5 Nf3 Nc6 Bc4 Bc5 O-O Nf6 d4 Bxd4 Nxd4 Nxd4 Bg5 d6"),
 ("rousseau", "Rousseau Gambit", "black", "Challenge the Italian bishop with ...f5 and weigh the risk to the king.",
  "e4 e5 Nf3 Nc6 Bc4 f5 d3 fxe4 dxe4 Nf6 O-O d6"),
)

# Structure, plan, comparison, variations, unseen challenges.
DETAILS = {
 "bishops": (
  "White develops Bc4 on move two, keeping the king's knight flexible. The bishop eyes f7 while the e-pawns occupy the centre.",
  "Choose Nf3 and d3 for a quiet Italian setup, or challenge the centre with d4 when it is tactically supported.",
  "The Italian Game usually begins with Nf3 and ...Nc6 before Bc4. Playing Bc4 first gives Black additional replies such as ...Nf6 and ...c6.",
  ("e4 e5 Bc4 Bc5 d3 Nf6 Nc3 Nc6",
   "e4 e5 Bc4 Nf6 d4 exd4 Nf3 Nc6",
   "e4 e5 Bc4 c6 d4 d5 exd5 cxd5 Bb5+"),
  ("e4 e5 Bc4 Nf6 d3 c6 Nf3 d5",
   "e4 e5 Bc4 Bc5 Qh5 Nf6 Qf3 O-O")),
 "two-knights": (
  "After Bc4, ...Nf6 attacks e4 and develops a piece. White can advance Ng5 to bring two attackers against f7.",
  "Answer Ng5 with ...d5, using a central counterattack. In the sharp line ...Na5 attacks the bishop while preparing to recover material.",
  "The quieter Italian ...Bc5 reinforces the centre. The Two Knights lets White pressure f7 and relies on timely central counterplay.",
  ("e4 e5 Nf3 Nc6 Bc4 Nf6 d3 Bc5 O-O d6",
   "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Nxd5 d4",
   "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Na5 Bf1 h6"),
  ("e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Nxd5 Nxf7 Kxf7 Qf3+ Ke6",
   "e4 e5 Nf3 Nc6 Bc4 Nf6 d4 exd4 O-O Nxe4 Re1 d5")),
 "deutz": (
  "White castles before playing d4 in the Italian. The central offer opens lines and can lead to a sharp Max Lange Attack.",
  "Use development and king safety to justify opening the centre. After ...exd4, e5 attacks the f6 knight; calculate the central counter ...d5.",
  "The Scotch opens the centre earlier. Here both bishops and knights are developed and White has castled, so tactical details change quickly.",
  ("e4 e5 Nf3 Nc6 Bc4 Bc5 O-O Nf6 d4 exd4 e5 d5 exf6 dxc4",
   "e4 e5 Nf3 Nc6 Bc4 Bc5 O-O Nf6 d4 Nxd4 Nxd4 exd4 e5 d5",
   "e4 e5 Nf3 Nc6 Bc4 Bc5 O-O Nf6 d4 Bxd4 Nxd4 Nxd4 Be3"),
  ("e4 e5 Nf3 Nc6 Bc4 Bc5 O-O Nf6 d4 exd4 e5 Ng4 Bxf7+ Kxf7",
   "e4 e5 Nf3 Nc6 Bc4 Bc5 O-O Nf6 d4 Bxd4 Nxd4 Nxd4 Bg5 d6 f4")),
 "rousseau": (
  "Black advances the f-pawn against Bc4. The attack on e4 gains central influence but leaves the king's diagonal and e8–h5 routes more exposed.",
  "Meet White's centre actively, develop the knights and castle when safe. The pawn offer needs calculation if White opens the centre immediately.",
  "The normal Italian ...Bc5 develops a piece. The Rousseau spends a tempo on ...f5 and accepts additional king-safety risks for counterplay.",
  ("e4 e5 Nf3 Nc6 Bc4 f5 d4 fxe4 Nxe5 Nxe5 dxe5 c6",
   "e4 e5 Nf3 Nc6 Bc4 f5 Bd3 fxe4 Bxe4 Nf6 Nc3 d5",
   "e4 e5 Nf3 Nc6 Bc4 f5 exf5 e4 Ng5 Nf6 d3 d5"),
  ("e4 e5 Nf3 Nc6 Bc4 f5 Ng5 d5 exd5 Na5 Bb5+ c6",
   "e4 e5 Nf3 Nc6 Bc4 f5 d3 fxe4 dxe4 Nf6 O-O d6 Re1")),
}

# Named tactical branches are studied with their defensive alternatives.
BRANCHES = {
 "bishops": (
  ("Légal's mate", "e4 e5 Bc4 d6 Nf3 Bg4 Nc3 g6 Nxe5 Bxd1 Bxf7+ Ke7 Nd5#",
   "The pin on f3 is relative. Taking the queen allows the bishops and knights to coordinate against the king. Black can decline the queen."),
 ),
 "two-knights": (
  ("Traxler counterattack", "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 Bc5 Nxf7 Bxf2+ Kxf2 Nxe4+ Kg1 Qh4",
   "Black counterattacks f2 instead of defending f7. The king is exposed on both sides; White can also consider the quieter Bxf7+."),
 ),
}

# Labels for the already included side lines.
LINE_NOTES = {
 "bishops": (
  ("Quiet setup", "e4 e5 Bc4 Bc5 d3 Nf6 Nc3 Nc6", "Both sides develop naturally. Watch the central break before moving the f-pawn."),
  ("Central challenge", "e4 e5 Bc4 Nf6 d4 exd4 Nf3 Nc6", "White develops with tempo and can recover the central pawn when safe."),
  ("Black's ...c6 response", "e4 e5 Bc4 c6 d4 d5 exd5 cxd5 Bb5+", "The bishop is attacked by ...d5, so the check buys time to reposition."),
 ),
 "two-knights": (
  ("Quiet Two Knights", "e4 e5 Nf3 Nc6 Bc4 Nf6 d3 Bc5 O-O d6", "White avoids the immediate f7 attack and both sides prepare central play."),
  ("Fried Liver Attack", "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Nxd5 Nxf7 Kxf7 Qf3+ Ke6", "Taking on f7 exposes the king. Compare this with the safer ...Na5 defence before accepting the sacrifice."),
  ("Knight recapture", "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Nxd5 d4", "The central recapture allows the f7 sacrifice. Check the king's escape squares and White's d-pawn support."),
 ),
 "deutz": (
  ("Max Lange Attack", "e4 e5 Nf3 Nc6 Bc4 Bc5 O-O Nf6 d4 exd4 e5 d5 exf6 dxc4", "White attacks the knight while Black attacks the bishop. Count the material and checks after the exchanges."),
  ("Knight capture on d4", "e4 e5 Nf3 Nc6 Bc4 Bc5 O-O Nf6 d4 Nxd4 Nxd4 exd4 e5 d5", "Black changes the capture order. The pawn advance attacks a knight, so calculate the response."),
  ("Bishop capture on d4", "e4 e5 Nf3 Nc6 Bc4 Bc5 O-O Nf6 d4 Bxd4 Nxd4 Nxd4 Be3", "White develops against the central knight. Compare activity and the possible exchanges."),
 ),
 "rousseau": (
  ("Central counter with d4", "e4 e5 Nf3 Nc6 Bc4 f5 d4 fxe4 Nxe5 Nxe5 dxe5 c6", "White opens the centre while Black accepts the challenge. The resulting e5 pawn can restrict development."),
  ("Declining with Bd3", "e4 e5 Nf3 Nc6 Bc4 f5 Bd3 fxe4 Bxe4 Nf6 Nc3 d5", "The bishop retreats and can recapture on e4. Black uses ...d5 to gain time against it."),
  ("Accepting on f5", "e4 e5 Nf3 Nc6 Bc4 f5 exf5 e4 Ng5 Nf6 d3 d5", "White takes the f-pawn, while Black gains space with ...e4. Check the knight and bishop before chasing material."),
 ),
}

TACTICAL_BRANCHES = {
 "rousseau": (
  ("Queen trap on the e-file", "e4 e5 Nf3 Nc6 Bc4 f5 exf5 e4 Qe2 Qe7 Ng1 Nf6 d3 Nd4 Qd1 Nxc2+ Qxc2 exd3+",
   "After ...Nxc2+, taking the knight uncovers the queen's check on e1. The pawn also attacks the white queen. White can avoid this trap by choosing a different plan earlier."),
 ),
 "deutz": (
  ("Punishing ...Ng4", "e4 e5 Nf3 Nc6 Bc4 Bc5 O-O Nf6 d4 exd4 e5 Ng4 Bxf7+ Kxf7 Ng5+ Kg8 Qxg4",
   "The knight retreat leaves f7 vulnerable. The check on f7 gains time to attack the knight with the queen."),
 ),
}

# The Bishop's Opening can transpose to the Blackburne Shilling trap.
TACTICAL_BRANCHES["bishops"] = (
 ("Blackburne Shilling trap", "e4 e5 Bc4 Nc6 Nf3 Nd4 Nxe5 Qg5 Nxf7 Qxg2 Rf1 Qxe4+ Be2 Nf3#",
  "The knight on d4 and queen on g2 coordinate against the king. White can avoid the trap by declining the e5 pawn."),
)

# Gambit transpositions and the alternative central attack.
TACTICAL_BRANCHES["bishops"] += (
 ("Urusov Gambit", "e4 e5 Bc4 Nf6 d4 exd4 Nf3 Nxe4 Qxd4",
  "White offers central pawns to accelerate development. Check the exposed king and the concrete threats before accepting."),
 ("Evans Gambit transposition", "e4 e5 Bc4 Bc5 Nf3 Nc6 b4 Bxb4 c3 Ba5",
  "The b-pawn buys time to build a centre with c3 and d4. Black may return the pawn to complete development."),
)
TACTICAL_BRANCHES["two-knights"] = (
 ("Lolli Attack", "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Nxd5 d4 exd4 O-O Be7",
  "White supports the attack by opening the centre. Black should compare this with the immediate sacrifice on f7."),
)

GAMBIT_PARENTS = {"deutz": "Italian Game", "rousseau": "Italian Game"}
