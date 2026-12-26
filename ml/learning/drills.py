"""Additional practice and challenge positions for the new middlegame courses."""
from ml.learning.catalog import ex

EXTRA = {
    "minority-attack": (
        ex("d4 d5 c4 e6 Nc3 Nf6 cxd5 exd5 Bg5 Be7 e3 c6 Nf3 O-O", "b4 a6 a4", "b4 starts the minority advance. a4 supports the queenside expansion after ...a6.", "Advance the b-pawn."),
        ex("d4 d5 c4 e6 Nc3 Nf6 cxd5 exd5 Bg5 Be7 e3 c6 Nf3 O-O b4 a6", "b5 axb5 Nxb5", "The exchange puts the knight on b5. Compare the new targets with Black's activity.", "Challenge the queenside chain.")),
    "opposite-castling": (
        ex("e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 g6 Be3 Bg7 Qd2 Nc6 O-O-O O-O", "h4 d5", "h4 prepares a kingside advance. ...d5 challenges the centre before the attack develops.", "Advance the h-pawn."),
        ex("e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 g6 Be3 Bg7 Qd2 Nc6 O-O-O O-O h4 d5", "g4 Nxd4", "g4 continues the attack, but ...Nxd4 removes a central knight. Compare the tempo of both attacks.", "Continue the kingside advance.")),
    "piece-coordination": (
        ex("e4 e5 Nf3 Nc6 Bc4 Nf6 d3 Bc5 O-O O-O", "Re1 d6 c3", "The rook supports e4 and c3 prepares the central break.", "Support the central pawn with a rook."),
        ex("d4 d5 c4 e6 Nc3 Nf6 Nf3 Be7 Bg5 O-O e3 Nbd7", "Rc1 c6 Bd3", "Rc1 uses the c-file and Bd3 coordinates the bishop with the kingside pieces.", "Bring a rook to the c-file.")),
    "initiative-tempo": (
        ex("e4 e5 Nf3 Nc6 Bc4 Nf6 d3 Bc5", "Bg5 h6 Bh4", "Bg5 pins the knight to the queen. After ...h6 the bishop retreats and maintains pressure.", "Develop with pressure on the knight."),
        ex("e4 e5 Nf3 Nc6 Nxe5 Nxe5", "d4 Ng6 d5", "d4 attacks the knight and takes central space. The next advance gains space while challenging Black's position.", "Attack the knight with a central pawn.")),
    "positional-sacrifices": (
        ex("e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6 Be3 e5 Nb3 Be6 f3 Nbd7 Qd2 b5 O-O-O Rc8 g4 b4", "Ne2 Rxc2+ Qxc2", "Ne2 moves the knight away from the c-file. Black can consider sacrificing the rook on c2, so calculate the consequences near White's king.", "Move the c3 knight away from the file."),
        ex("e4 c5 Nf3 Nc6 d4 cxd4 Nxd4 g6 Nc3 Bg7 Be3 Nf6 Bc4 O-O Bb3 d6 f3 Bd7 Qd2 Rc8 O-O-O Ne5 g4 h5 g5", "Rxc3 bxc3 Nh7", "The exchange changes White's pawn structure while the knight retreats. Check whether the active pieces justify the material cost.", "Examine the exchange on c3.")),
    "favourable-endgames": (
        ex("fen:r2q2k1/5ppp/8/3Q4/2P5/8/5PPP/R5K1 w - - 0 1", "Qxd8+ Rxd8", "The queens come off and the passed c-pawn remains. Check the rook's activity before pushing it.", "Consider the queen exchange on d8."),
        ex("fen:3r2k1/5ppp/8/2P5/3Q4/8/5PPP/R2q2K1 w - - 0 1", "Qxd1 Rxd1+", "The queen trade reaches a rook ending. Check the back rank and passed pawn before choosing a king route.", "Look for the queen trade on d1.")),
}
