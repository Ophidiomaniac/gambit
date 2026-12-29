import math
import chess

CLASSIFIER_VERSION = "gambit-v6"
BRILLIANT_MIN_EXPECTED_POINTS = 0.65
GREAT_EXPECTED_POINTS_GAP = 0.15
VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}
BOOK_LINES = [
    "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7",
    "e4 e5 Nf3 Nc6 Bc4 Bc5",
    "e4 e5 Nf3 Nc6 d4 exd4",
    "e4 c5 Nf3 d6 d4 cxd4",
    "e4 c5 Nf3 Nc6",
    "e4 c5 Nf3 e6",
    "e4 e6 d4 d5",
    "e4 c6 d4 d5",
    "d4 d5 c4 e6 Nc3 Nf6",
    "d4 d5 c4 c6",
    "d4 Nf6 c4 e6 Nc3 Bb4",
    "d4 Nf6 c4 g6 Nc3 Bg7",
    "c4 e5", "Nf3 d5",
]


def book_moves():
    result = set()
    for line in BOOK_LINES:
        board = chess.Board()
        for san in line.split():
            move = board.parse_san(san)
            result.add((board.fen(), move.uci()))
            board.push(move)
    return result


BOOK = book_moves()


def score_data(score):
    white = score.white()
    numeric = white.score(mate_score=10000)
    numeric = numeric if numeric is not None else 0
    mate = white.mate()
    if mate == 0:
        mate = 1 if numeric > 0 else -1
    probability = 1 / (1 + math.exp(-max(-2000, min(2000, numeric)) / 250))
    return {"cp": white.score(), "mate": mate, "numeric": numeric, "white_probability": round(probability, 5)}


def perspective(data, colour):
    return data["white_probability"] if colour == chess.WHITE else 1 - data["white_probability"]


def material(board, colour):
    return sum(value * (len(board.pieces(piece, colour)) - len(board.pieces(piece, not colour)))
                        for piece, value in VALUES.items())


def captures_moved_piece(board, reply, square):
    if not board.is_capture(reply):
        return False
    captured_square = reply.to_square
    if board.is_en_passant(reply):
        captured_square += -8 if board.turn == chess.WHITE else 8
    return captured_square == square


def mate_in_one(board):
    """Return a legal mating move, if one exists, without relying on the PV."""
    cursor = board.copy(stack=False)
    for move in list(cursor.legal_moves):
        if not cursor.gives_check(move):
            continue
        cursor.push(move)
        mate = cursor.is_checkmate()
        cursor.pop()
        if mate:
            return move
    return None


def decisive_pawn_sacrifice(board, move):
    """Allow pawn sacrifices only for a verified immediate pawn-ending win.

    Require a genuine offer and a winning promotion or mate on the next move
    against every reply. Syzygy must confirm promotions when they do not mate.
    """
    if board.piece_type_at(move.from_square) != chess.PAWN:
        return False
    if any(p.piece_type not in (chess.KING, chess.PAWN) for p in board.piece_map().values()):
        return False
    if not genuine_offer(board, move):
        return False
    from ml.endgames import syzygy
    cursor = board.copy(stack=False)
    cursor.push(move)
    replies = list(cursor.legal_moves)
    if not replies:
        return False
    table = syzygy.tables()
    for reply in replies:
        cursor.push(reply)
        wins = False
        for continuation in list(cursor.legal_moves):
            if not continuation.promotion and not cursor.gives_check(continuation):
                continue
            cursor.push(continuation)
            try:
                wins = cursor.is_checkmate()
                if (not wins and continuation.promotion and table is not None
                        and len(cursor.piece_map()) <= 5):
                    # WDL is from the defender's perspective after promotion.
                    wins = table.probe_wdl(cursor) == -2
            except (KeyError, OSError, ValueError):
                wins = False
            finally:
                cursor.pop()
            if wins:
                break
        cursor.pop()
        if not wins:
            return False
    return True


def static_exchange(board, move):
    """Estimate the mover's net material on the destination square.

    Both sides may stop exchanging. Legal recaptures include newly opened
    sliding attacks and account for pins, en passant and promotions.
    """
    if move not in board.legal_moves:
        raise ValueError("Illegal move")
    mover = board.turn
    initial = material(board, mover)
    cursor = board.copy(stack=False)
    cursor.push(move)
    target = move.to_square

    def exchange():
        value = material(cursor, mover) - initial
        maximize = cursor.turn == mover
        for reply in list(cursor.generate_legal_captures()):
            if reply.to_square != target:
                continue
            cursor.push(reply)
            try:
                result = exchange()
            finally:
                cursor.pop()
            value = max(value, result) if maximize else min(value, result)
        return value

    return exchange()


def only_sound_move(board, lines):
    """Treat a move as critical when alternatives lose the advantage."""
    if board.legal_moves.count() == 1:
        return True
    if len(lines) < 2:
        return True  # Insufficient evidence to award Brilliant.
    best = perspective(lines[0], board.turn)
    second = perspective(lines[1], board.turn)
    return second < 0.60 and best - second >= GREAT_EXPECTED_POINTS_GAP


def sacrifice(board, move, line):
    pv = line.get("uci", [])
    if len(pv) < 4 or pv[0] != move.uci():
        return False
    cursor = board.copy()
    colour, initial = board.turn, material(board, board.turn)
    try:
        cursor.push(move)
        reply = chess.Move.from_uci(pv[1])
        if reply not in cursor.legal_moves or not captures_moved_piece(cursor, reply, move.to_square):
            return False
        cursor.push(reply)
        for uci in pv[2:4]:
            m = chess.Move.from_uci(uci)
            if m not in cursor.legal_moves:
                return False
            cursor.push(m)
        # A sound exchange sacrifice may concede only a single net pawn after
        # the tactical sequence. Requiring two full points misses positions
        # where a minor piece is traded for two pawns and the attack continues.
        return material(cursor, colour) <= initial - 1
    except ValueError:
        return False


def genuine_offer(board, move):
    """Check whether accepting the offered piece costs material even after recapture.

    A pawn fork defended by another pawn is not a sacrifice merely because
    the opponent could capture the pawn.
    """
    mover = board.turn
    initial = material(board, mover)
    cursor = board.copy(stack=False)
    cursor.push(move)
    captures = [m for m in cursor.legal_moves
                if captures_moved_piece(cursor, m, move.to_square)]
    for capture in captures:
        reply = cursor.copy(stack=False)
        reply.push(capture)
        best_material = material(reply, mover)
        for recapture in list(reply.legal_moves):
            if reply.is_capture(recapture) and recapture.to_square == capture.to_square:
                reply.push(recapture)
                best_material = max(best_material, material(reply, mover))
                reply.pop()
        if best_material <= initial - 1:
            return True
    return False


def tactical_offer(board, move, line):
    """A hanging piece is declined because the best continuation wins more."""
    pv = line.get("uci", [])
    if len(pv) < 3 or pv[0] != move.uci() or not genuine_offer(board, move):
        return False
    cursor = board.copy(stack=False)
    mover = board.turn
    cursor.push(move)
    offered = cursor.piece_at(move.to_square)
    if not offered or not any(captures_moved_piece(cursor, candidate, move.to_square)
                              for candidate in cursor.legal_moves):
        return False
    try:
        response = chess.Move.from_uci(pv[1])
        if response not in cursor.legal_moves or captures_moved_piece(cursor, response, move.to_square):
            return False
        cursor.push(response)
        continuation = chess.Move.from_uci(pv[2])
        if continuation not in cursor.legal_moves:
            return False
        if cursor.gives_check(continuation):
            after = cursor.copy(stack=False)
            after.push(continuation)
            if after.is_checkmate():
                return True
        if not cursor.is_capture(continuation):
            return False
        captured = cursor.piece_at(continuation.to_square)
        return bool(captured and captured.color != mover and VALUES[captured.piece_type] > VALUES[offered.piece_type])
    except ValueError:
        return False


def tactical_threat(board, move):
    """Conservative fork or mate-in-one threat, excluding captures and checks."""
    if board.is_capture(move) or board.gives_check(move):
        return None
    cursor = board.copy(stack=False)
    colour = board.turn
    cursor.push(move)
    targets = [sq for sq in cursor.attacks(move.to_square)
               if cursor.color_at(sq) == (not colour)
               and cursor.piece_type_at(sq) in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN, chess.KING)]
    if len(targets) >= 2:
        return "fork"
    cursor.turn = colour
    cursor.ep_square = None
    for threat in cursor.legal_moves:
        cursor.push(threat)
        mate = cursor.is_checkmate()
        cursor.pop()
        if mate:
            return "mate threat"
    return None


def tricky(board, move, lines):
    if not lines or not lines[0].get("uci"):
        return False
    best = chess.Move.from_uci(lines[0]["uci"][0])
    threat = tactical_threat(board, move)
    return bool(threat and (best not in board.legal_moves or tactical_threat(board, best) != threat))


def classify(board, move, before, after, lines):
    colour = board.turn
    p_before, p_after = perspective(before, colour), perspective(after, colour)
    best = bool(lines and lines[0]["uci"] and lines[0]["uci"][0] == move.uci())
    loss = 0 if best else max(0, p_before - p_after)
    sign = 1 if colour else -1
    cp_loss = 0 if best else max(0, min(10000, (before["numeric"] - after["numeric"]) * sign))
    forced = board.legal_moves.count() == 1
    played = board.copy(stack=False)
    played.push(move)
    missed_mate = not played.is_checkmate() and mate_in_one(board) is not None
    pawn_move = board.piece_type_at(move.from_square) == chess.PAWN
    brilliant = False
    if (best and p_after >= BRILLIANT_MIN_EXPECTED_POINTS and not forced
            and not missed_mate and not only_sound_move(board, lines)):
        if pawn_move:
            brilliant = static_exchange(board, move) < 0 and decisive_pawn_sacrifice(board, move)
        else:
            brilliant = static_exchange(board, move) < 0
    if missed_mate:
        label = "Miss"
    elif (board.fen(), move.uci()) in BOOK and loss <= .04:
        label = "Book"
    elif brilliant:
        label = "Brilliant"
    elif (best and not forced and len(lines) > 1
          and p_before - perspective(lines[1], colour) >= GREAT_EXPECTED_POINTS_GAP):
        label = "Great"
    elif best or forced:
        label = "Best"
    elif p_before >= .75 and p_after <= .55:
        label = "Miss"
    elif loss <= .02:
        label = "Excellent"
    elif loss <= .05:
        label = "Good"
    elif loss <= .10:
        label = "Inaccuracy"
    elif loss <= .20:
        label = "Mistake"
    else:
        label = "Blunder"
    if label in ("Good", "Inaccuracy") and not forced and tricky(board, move, lines):
        label = "Tricky"
    return label, int(cp_loss), forced


ACCURATE_LABELS = frozenset({"book", "excellent", "best", "great", "brilliant", "tricky"})


def accurate_label(label):
    return label.lower() in ACCURATE_LABELS


def label_credit(label):
    return 1.0 if accurate_label(label) else 0.5 if label.lower() == "good" else 0.0


def accuracy_percent(labels):
    labels = list(labels)
    return round(100 * sum(label_credit(label) for label in labels) / len(labels), 1) if labels else None


def accuracy_from_counts(counts):
    total = sum(counts.values())
    return round(100 * sum(n * label_credit(label) for label, n in counts.items()) / total, 1) if total else None
