"""Additional practical endgame studies. Positions are authored for instruction."""
import chess


def position(pieces, turn=chess.WHITE):
    board = chess.Board(None)
    for item in pieces.split():
        board.set_piece_at(chess.parse_square(item[1:]), chess.Piece.from_symbol(item[0]))
    board.turn = turn
    if not board.is_valid():
        raise ValueError("Invalid endgame position: " + pieces)
    return board.fen()


# White to move. Positions teach a technique; their result depends on the position.
STUDIES = (
 ("lucena", "Lucena position", "Build a bridge with the rook to shelter a king and promote a passed pawn.",
  ("Kc8 Pc7 Rd1 kg7 ra2", "Kd8 Pd7 Re1 kh7 rb2", "Kf8 Pf7 Re1 kb7 rh2")),
 ("philidor", "Philidor defence", "Hold a rook ending by cutting off the attacking king from the sixth rank.",
  ("Ke4 Pe5 Rb1 ke8 ra6", "Kd4 Pd5 Rc1 kd8 rh6", "Kf4 Pf5 Ra1 kf8 rb6")),
 ("rook-passer", "Rooks and passed pawns", "Compare rook activity, checks and the placement of the rook behind a passed pawn.",
  ("Kg3 Ra1 Pc5 kg7 rc8", "Ke4 Rb1 Pd5 kg6 ra7", "Kf3 Rc1 Pf5 kg8 ra6")),
 ("opposite-bishops", "Opposite-coloured bishops", "Build a blockade and look for ways to create a second weakness.",
  ("Kf3 Bc4 Pa4 Pe5 kg6 bf8 pa5 pf7", "Kd3 Be3 Pb4 Pg4 kf6 bc8 pb5 pg6", "Kg3 Bd3 Pa5 Pf4 ke6 bg7 pa6 pf5")),
 ("wrong-bishop", "Wrong bishop and rook pawn", "Recognise the drawing corner when a bishop cannot control the pawn's promotion square.",
  ("Kf6 Ph6 Be4 kh8", "Kc6 Pa6 Bc3 ka8", "Kf5 Ph5 Bc4 kh8")),
 ("queen-pawn", "Queen against a pawn", "Win the pawn while avoiding stalemate and promotion threats.",
  ("Ke5 Qe4 kb1 pc2", "Kf4 Qd5 ka1 pb2", "Ke4 Qg4 kh2 pg2")),
 ("triangulation", "Triangulation and spare tempi", "Change whose turn it is by rerouting the king while holding key squares.",
  ("Kd5 Pb6 Pc5 kd7 pb7", "Kb3 Pa2 Pc4 ka5 pc5", "Kc5 Pa5 Pc6 kc7 pa6")),
 ("connected-passers", "Connected passed pawns", "Coordinate adjacent passed pawns with the king and calculate promotion races.",
  ("Kc4 Pc5 Pd5 kg7 pa5", "Kf4 Pe5 Pf5 kb7 pa4", "Kd4 Pb5 Pc5 kh7 pg4")),
 ("rook-versus-pawn", "Rook against a pawn", "Stop a dangerous pawn by checking from the side or cutting off the king.",
  ("Kf4 Ra1 kh3 pg2", "Kd4 Rh1 kb3 pc2", "Kf3 Ra2 kh3 pg3")),
)

BLACK_STUDIES = {"philidor", "wrong-bishop"}

COURSES = tuple((ident, title, idea, tuple(position(p, chess.BLACK if ident in BLACK_STUDIES else chess.WHITE) for p in positions))
                for ident, title, idea, positions in STUDIES)
