"""Group detailed opening names into reporting families."""
import io
import re
import unicodedata

import chess.pgn


def normalized(text):
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode()
    text = text.lower().replace("'", "").replace("\u2019", "")
    text = re.sub(r"\bdefence\b", "defense", text)
    text = re.sub(r"\bcentre\b", "center", text)
    return " ".join(re.findall(r"[a-z0-9]+", text))


# Longer aliases take priority. Gambits within an opening share its family.
FAMILIES = {
    "King's Indian Defense": ("kings indian defense",),
    "King's Indian Attack": ("kings indian attack",),
    "Queen's Indian Defense": ("queens indian defense",),
    "Bogo-Indian Defense": ("bogo indian defense",),
    "Nimzo-Indian Defense": ("nimzo indian defense",),
    "Old Indian Defense": ("old indian defense",),
    "Grünfeld Defense": ("grunfeld defense",),
    "Benoni Defense": ("benoni defense", "modern benoni"),
    "Benko Gambit": ("benko gambit", "volga gambit"),
    "Dutch Defense": ("dutch defense",),
    "Budapest Gambit": ("budapest gambit",),
    "Blumenfeld Gambit": ("blumenfeld gambit",),
    "Slav Defense": ("slav defense",),
    "Semi-Slav Defense": ("semi slav defense",),
    "Queen's Gambit": ("queens gambit",),
    "Queen's Pawn Opening": ("queens pawn opening",),
    "London System": ("london system", "london opening"),
    "Colle System": ("colle system", "colle opening"),
    "Torre Attack": ("torre attack",),
    "Trompowsky Attack": ("trompowsky attack",),
    "Jobava London": ("jobava london",),
    "English Opening": ("english opening", "english attack"),
    "Réti Opening": ("reti opening", "reti system"),
    "Catalan Opening": ("catalan opening",),
    "King's Pawn Opening": ("kings pawn opening",),
    "Italian Game": ("italian game", "giuoco piano", "giuoco pianissimo", "two knights defense",
                     "two knights defence", "rousseau gambit", "deutz gambit", "evans gambit"),
    "Bishop's Opening": ("bishops opening",),
    "Ruy Lopez": ("ruy lopez", "spanish opening", "spanish game"),
    "Scotch Game": ("scotch game", "scotch gambit"),
    "Vienna Game": ("vienna game", "vienna gambit"),
    "King's Gambit": ("kings gambit",),
    "Four Knights Game": ("four knights game",),
    "Three Knights Opening": ("three knights opening",),
    "Petrov's Defense": ("petrovs defense", "petroff defense", "petrov defense", "russian game"),
    "Philidor Defense": ("philidor defense",),
    "Ponziani Opening": ("ponziani opening",),
    "Sicilian Defense": ("sicilian defense",),
    "French Defense": ("french defense",),
    "Caro-Kann Defense": ("caro kann defense",),
    "Scandinavian Defense": ("scandinavian defense",),
    "Pirc Defense": ("pirc defense",),
    "Modern Defense": ("modern defense",),
    "Alekhine's Defense": ("alekhines defense", "alekhine defense"),
    "Owen's Defense": ("owens defense",),
    "St. George Defense": ("st george defense",),
}
ALIASES = sorted(((normalized(alias), name) for name, aliases in FAMILIES.items()
                  for alias in aliases), key=lambda pair: len(pair[0]), reverse=True)

# Used when a PGN has no opening tag. Match the most specific known prefix.
PREFIXES = (
    ("e4 e5 Nf3 Nc6 Bc4", "Italian Game"), ("e4 e5 Nf3 Nc6 Bb5", "Ruy Lopez"),
    ("e4 e5 Nf3 Nc6 d4", "Scotch Game"), ("e4 e5 Nc3", "Vienna Game"),
    ("e4 e5 Bc4", "Bishop's Opening"), ("e4 e5 f4", "King's Gambit"),
    ("e4 e5 Nf3 Nf6", "Petrov's Defense"), ("e4 e5 Nf3 d6", "Philidor Defense"),
    ("e4 e5 Nf3 Nc6 Nc3", "Three Knights Opening"),
    ("e4 e5 Nf3 Nc6 d3", "King's Pawn Opening"),
    ("e4 c5", "Sicilian Defense"), ("e4 e6", "French Defense"),
    ("e4 c6", "Caro-Kann Defense"), ("e4 d5", "Scandinavian Defense"),
    ("e4 Nf6", "Alekhine's Defense"), ("e4 d6", "Pirc Defense"),
    ("e4 g6", "Modern Defense"), ("d4 d5 c4 c6", "Slav Defense"),
    ("d4 d5 c4", "Queen's Gambit"), ("d4 Nf6 c4 g6 Nc3 Bg7 e4 d6", "King's Indian Defense"),
    ("d4 Nf6 c4 e6 Nc3 Bb4", "Nimzo-Indian Defense"),
    ("d4 Nf6 c4 g6", "King's Indian Defense"), ("d4 Nf6 c4 e6 Nf3 b6", "Queen's Indian Defense"),
    ("d4 d5 Nf3 Nf6 Bf4", "London System"), ("d4 d5 Bf4", "London System"),
    ("c4", "English Opening"), ("Nf3", "Réti Opening"),
    ("d4", "Queen's Pawn Opening"), ("e4", "King's Pawn Opening"),
)


def from_moves(pgn):
    try:
        game = chess.pgn.read_game(io.StringIO(pgn or ""))
        if not game or game.board().fen() != chess.pgn.Game().board().fen():
            return None
        board, sans = game.board(), []
        for move in game.mainline_moves():
            sans.append(board.san(move))
            board.push(move)
            if len(sans) >= 16:
                break
        line = " ".join(sans) + " "
        return next((name for prefix, name in PREFIXES if line.startswith(prefix + " ")), None)
    except (ValueError, TypeError, IndexError):
        return None


def family(name, pgn=None):
    text = normalized(name)
    if text:
        for alias, canonical in ALIASES:
            if text == alias or text.startswith(alias + " "):
                return canonical
        # Unknown tags retain the main name before a variation or move suffix.
        base = re.split(r"[,;:]|\bvariation\b|\bdefence\b(?=\s+\d)|\b\d+\s*\.",
                        name, maxsplit=1, flags=re.I)[0].strip()
        if base:
            return base
    return from_moves(pgn)
