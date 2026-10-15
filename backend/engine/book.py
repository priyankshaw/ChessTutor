import os
import json
import logging
from typing import Optional, Dict, List, Set
import chess

logger = logging.getLogger(__name__)

DATA_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data",
    "openings_compiled.json"
)

OPENINGS_MAP: Dict[str, Dict[str, str]] = {}
PREFIX_SET: Set[str] = set()
FEN_TO_OPENING: Dict[str, Dict[str, str]] = {}
BOOK_FENS: Set[str] = set()

# Essential core fallback in case the compiled file is unavailable
FALLBACK_OPENINGS = {
    "e4": {"eco": "B00", "name": "King's Pawn Opening"},
    "e4 e5": {"eco": "C20", "name": "Open Game"},
    "e4 e5 Nf3": {"eco": "C40", "name": "King's Knight Opening"},
    "e4 e5 Nf3 Nc6": {"eco": "C44", "name": "King's Knight Opening: Normal Line"},
    "e4 e5 Nf3 Nc6 Bc4": {"eco": "C50", "name": "Italian Game"},
    "e4 e5 Nf3 Nc6 Bc4 Bc5": {"eco": "C53", "name": "Italian Game: Giuoco Piano"},
    "e4 e5 Nf3 Nc6 Bc4 Bc5 c3": {"eco": "C53", "name": "Italian Game: Giuoco Piano, Main Line"},
    "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6": {"eco": "C54", "name": "Italian Game: Giuoco Piano, Classical Variation"},
    "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 d4": {"eco": "C54", "name": "Italian Game: Giuoco Piano, Center Attack"},
    "e4 e5 Nf3 Nc6 Bc4 Bc5 d3": {"eco": "C50", "name": "Italian Game: Giuoco Pianissimo"},
    "e4 e5 Nf3 Nc6 Bc4 Bc5 b4": {"eco": "C51", "name": "Italian Game: Evans Gambit"},
    "e4 e5 Nf3 Nc6 Bc4 Nf6": {"eco": "C55", "name": "Two Knights Defense"},
    "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5": {"eco": "C57", "name": "Two Knights Defense: Fried Liver Attack"},
    "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Na5": {"eco": "C58", "name": "Two Knights Defense: Polerio Defense"},
    "e4 e5 Nf3 Nc6 Bb5": {"eco": "C60", "name": "Ruy Lopez (Spanish Opening)"},
    "e4 e5 Nf3 Nc6 Bb5 a6": {"eco": "C68", "name": "Ruy Lopez: Morphy Defense"},
    "e4 e5 Nf3 Nc6 Bb5 a6 Ba4": {"eco": "C70", "name": "Ruy Lopez: Columbus Variation"},
    "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6": {"eco": "C78", "name": "Ruy Lopez: Closed Defense"},
    "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O": {"eco": "C78", "name": "Ruy Lopez: Closed, Main Line"},
    "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7": {"eco": "C84", "name": "Ruy Lopez: Closed System"},
    "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5 Bb3 d6 c3 O-O": {"eco": "C92", "name": "Ruy Lopez: Classical Closed"},
    "e4 e5 Nf3 Nc6 Bb5 a6 Bxc6": {"eco": "C68", "name": "Ruy Lopez: Exchange Variation"},
    "e4 e5 Nf3 Nc6 Bb5 Nf6": {"eco": "C65", "name": "Ruy Lopez: Berlin Defense"},
    "e4 e5 Nf3 Nc6 d4": {"eco": "C44", "name": "Scotch Game"},
    "e4 e5 Nf3 Nc6 d4 exd4 Nxd4": {"eco": "C45", "name": "Scotch Game: Mieses Variation"},
    "e4 e5 f4": {"eco": "C30", "name": "King's Gambit"},
    "e4 e5 f4 exf4": {"eco": "C33", "name": "King's Gambit Accepted"},
    "e4 e5 f4 exf4 Nf3": {"eco": "C34", "name": "King's Knight Gambit"},
    "e4 e5 Nc3": {"eco": "C25", "name": "Vienna Game"},
    "e4 e5 Nf3 d6": {"eco": "C41", "name": "Philidor Defense"},
    "e4 e5 Nf3 d6 d4": {"eco": "C41", "name": "Philidor Defense: Exchange Variation"},
    "e4 e5 Nf3 d6 d4 Bg4": {"eco": "C41", "name": "Philidor Defense: Duke of Brunswick Variation"},
    "e4 c5": {"eco": "B20", "name": "Sicilian Defense"},
    "e4 c5 Nf3": {"eco": "B27", "name": "Sicilian Defense: Open Preparation"},
    "e4 c5 Nf3 d6": {"eco": "B50", "name": "Sicilian Defense: Modern Line"},
    "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6": {"eco": "B90", "name": "Sicilian Defense: Najdorf Variation"},
    "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6 Be3": {"eco": "B90", "name": "Sicilian Defense: Najdorf Variation, English Attack"},
    "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 g6": {"eco": "B70", "name": "Sicilian Defense: Dragon Variation"},
    "e4 c5 Nf3 Nc6": {"eco": "B30", "name": "Sicilian Defense: Old Line"},
    "e4 c5 Nf3 Nc6 Bb5": {"eco": "B30", "name": "Sicilian Defense: Rossolimo Attack"},
    "e4 c5 Nf3 e6": {"eco": "B40", "name": "Sicilian Defense: French Variation"},
    "e4 c5 c3": {"eco": "B22", "name": "Sicilian Defense: Alapin Variation"},
    "e4 c5 Nc3": {"eco": "B23", "name": "Closed Sicilian"},
    "e4 e6": {"eco": "C00", "name": "French Defense"},
    "e4 e6 d4 d5": {"eco": "C01", "name": "French Defense: Normal Line"},
    "e4 e6 d4 d5 Nc3": {"eco": "C10", "name": "French Defense: Paulsen Variation"},
    "e4 e6 d4 d5 Nc3 Bb4": {"eco": "C15", "name": "French Defense: Winawer Variation"},
    "e4 e6 d4 d5 Nd2": {"eco": "C03", "name": "French Defense: Tarrasch Variation"},
    "e4 e6 d4 d5 e5": {"eco": "C02", "name": "French Defense: Advance Variation"},
    "e4 c6": {"eco": "B10", "name": "Caro-Kann Defense"},
    "e4 c6 d4 d5": {"eco": "B12", "name": "Caro-Kann Defense: Main Line"},
    "e4 c6 d4 d5 Nc3 dxe4 Nxe4 Bf5": {"eco": "B18", "name": "Caro-Kann Defense: Classical Variation"},
    "e4 c6 d4 d5 e5": {"eco": "B12", "name": "Caro-Kann Defense: Advance Variation"},
    "e4 d5": {"eco": "B01", "name": "Scandinavian Defense"},
    "e4 Nf6": {"eco": "B02", "name": "Alekhine's Defense"},
    "e4 g6": {"eco": "B06", "name": "Modern Defense"},
    "e4 d6": {"eco": "B07", "name": "Pirc Defense"},
    "d4": {"eco": "A40", "name": "Queen's Pawn Opening"},
    "d4 d5": {"eco": "D00", "name": "Queen's Pawn Game"},
    "d4 d5 c4": {"eco": "D06", "name": "Queen's Gambit"},
    "d4 d5 c4 e6": {"eco": "D30", "name": "Queen's Gambit Declined"},
    "d4 d5 c4 dxc4": {"eco": "D20", "name": "Queen's Gambit Accepted"},
    "d4 d5 c4 c6": {"eco": "D10", "name": "Slav Defense"},
    "d4 d5 Nf3 Nf6 Bf4": {"eco": "D02", "name": "London System"},
    "d4 Nf6": {"eco": "A45", "name": "Indian Defense"},
    "d4 Nf6 c4 e6 Nc3 Bb4": {"eco": "E20", "name": "Nimzo-Indian Defense"},
    "d4 Nf6 c4 e6 Nf3 b6": {"eco": "E12", "name": "Queen's Indian Defense"},
    "d4 Nf6 c4 e6 g3": {"eco": "E00", "name": "Catalan Opening"},
    "d4 Nf6 c4 g6": {"eco": "E60", "name": "King's Indian Defense"},
    "d4 Nf6 c4 g6 Nc3 d5": {"eco": "D80", "name": "Grünfeld Defense"},
    "d4 Nf6 c4 c5": {"eco": "A56", "name": "Benoni Defense"},
    "c4": {"eco": "A10", "name": "English Opening"},
    "c4 e5": {"eco": "A20", "name": "English Opening: King's English"},
    "c4 c5": {"eco": "A30", "name": "English Opening: Symmetrical Variation"},
    "Nf3": {"eco": "A04", "name": "Réti Opening"},
    "f4": {"eco": "A02", "name": "Bird's Opening"},
    "b3": {"eco": "A01", "name": "Nimzo-Larsen Attack"},
}

def _init_book():
    global OPENINGS_MAP, PREFIX_SET, FEN_TO_OPENING, BOOK_FENS
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            OPENINGS_MAP = data.get("openings", {})
            PREFIX_SET = set(data.get("prefix_list", []))
            FEN_TO_OPENING = data.get("fen_to_opening", {})
            BOOK_FENS = set(data.get("book_fens", []))
            logger.info(f"Loaded master ECO book: {len(OPENINGS_MAP)} variations, {len(BOOK_FENS)} FENs.")
            return
        except Exception as e:
            logger.error(f"Failed to load compiled openings: {e}")

    # Fallback to inline dataset
    OPENINGS_MAP = FALLBACK_OPENINGS.copy()
    for seq in OPENINGS_MAP:
        m_list = seq.split()
        for k in range(1, len(m_list) + 1):
            PREFIX_SET.add(" ".join(m_list[:k]))

_init_book()

def _standard_history_matches(san_history: List[str], board_after: Optional[chess.Board]) -> bool:
    if board_after is None:
        return True
    # Full reviews retain their root, so checking the opening never replays a long game.
    if len(board_after.move_stack) == len(san_history):
        return board_after.root().epd() == chess.Board().epd()
    if len(san_history) > 30:
        return False
    replay = chess.Board()
    try:
        for san in san_history:
            replay.push_san(san)
    except ValueError:
        return False
    return replay.epd() == board_after.epd()

def _is_step_in_book(sub_history: List[str], board: Optional[chess.Board] = None) -> bool:
    """Checks whether a single prefix or board position matches book theory."""
    seq = " ".join(sub_history).strip()
    if seq in PREFIX_SET or seq in OPENINGS_MAP:
        return True
    if board:
        try:
            epd = board.epd(en_passant='fen')
            return (epd in FEN_TO_OPENING) or (epd in BOOK_FENS)
        except Exception:
            pass
    return False

def is_unbroken_book_sequence(san_history: List[str]) -> bool:
    """
    Checks if EVERY move in san_history from move 1 to len(san_history)
    was a recognized book move in continuous succession.
    Once any move in the sequence is off-book, the sequence is broken and returns False.
    """
    if not san_history:
        return True

    seq = " ".join(san_history).strip()
    # Fast path: All standard lines in PREFIX_SET are unbroken prefixes by construction
    if seq in PREFIX_SET or seq in OPENINGS_MAP:
        return True

    # Check ply-by-ply to ensure no off-book move occurred earlier (transposition validation)
    b = chess.Board()
    for i, m in enumerate(san_history):
        try:
            b.push_san(m)
        except Exception:
            return False
        if not _is_step_in_book(san_history[:i + 1], b):
            return False
    return True

def check_book_move(san_history: List[str], board_after: Optional[chess.Board] = None) -> Optional[Dict[str, str]]:
    """
    Determines if the move played belongs to master opening book theory.
    Strictly enforces that book moves must follow an unbroken sequence from ply 1.
    If any preceding move in the sequence was off-book, returns None so that
    the move is evaluated and classified normally by the engine.
    """
    if not san_history or len(san_history) > 30:
        return None
    if not _standard_history_matches(san_history, board_after):
        return None

    # CRITICAL: Book moves must follow an unbroken sequence from ply 1.
    # If any prior move was off-book, subsequent moves cannot be book moves.
    if len(san_history) > 1 and not is_unbroken_book_sequence(san_history[:-1]):
        return None

    seq = " ".join(san_history).strip()

    # 1. Exact match in comprehensive openings database
    if seq in OPENINGS_MAP:
        return OPENINGS_MAP[seq]

    # 2. Check if sequence is a valid prefix of any known variation
    if seq in PREFIX_SET:
        return get_game_opening(san_history, board_after=board_after)

    # 3. Position-based lookup (supports valid transpositions where history was unbroken)
    if board_after:
        try:
            epd = board_after.epd(en_passant='fen')
            if epd in FEN_TO_OPENING:
                return FEN_TO_OPENING[epd]
            if epd in BOOK_FENS:
                return get_game_opening(san_history, board_after=board_after)
        except Exception:
            pass

    return None

def get_game_opening(san_history: List[str], board_after: Optional[chess.Board] = None) -> Dict[str, str]:
    """
    Finds the most specific opening name and ECO code from ECO A00 to E99.
    Traverses from the deepest move backward to find the exact named variation.
    """
    matched = {"eco": "A00", "name": "Custom / Unnamed Opening"}
    sequence_matches = _standard_history_matches(san_history, board_after)

    # 1. Longest sub-sequence match
    for i in range(min(30, len(san_history)) if sequence_matches else 0, 0, -1):
        sub_seq = " ".join(san_history[:i]).strip()
        if sub_seq in OPENINGS_MAP:
            return OPENINGS_MAP[sub_seq]

    # 2. Position-based FEN match
    if board_after:
        try:
            epd = board_after.epd(en_passant='fen')
            if epd in FEN_TO_OPENING:
                return FEN_TO_OPENING[epd]
        except Exception:
            pass

    # 3. First move fallback
    if san_history and sequence_matches:
        first = san_history[0]
        if first in OPENINGS_MAP:
            return OPENINGS_MAP[first]

    return matched
