import os
import json
import logging
from typing import Dict, List, Any, Optional
import chess
import chess.polyglot

logger = logging.getLogger(__name__)

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
OPENINGS_FILE = os.path.join(DATA_DIR, "openings.json")
MASTER_BOOK = os.path.join(DATA_DIR, "master_book.bin")
KOMODO_BOOK = os.path.join(DATA_DIR, "komodo.bin")

STRATEGIC_THEMES: Dict[str, str] = {
    "C50": "Italian Game: Rapid piece development aiming at f7, central struggle with c3/d4.",
    "C53": "Giuoco Piano: Classical Italian setup emphasizing pawn center reinforcement and kingside safety.",
    "C51": "Evans Gambit: Bold sacrifice of the b4 pawn to gain rapid tempi and total central dominance.",
    "C55": "Two Knights Defense: Sharp tactical battle where Black challenges White's e4 pawn immediately.",
    "C60": "Ruy Lopez: Deep strategic opening applying indirect pressure to Black's e5 pawn via the c6 knight.",
    "C65": "Berlin Defense: Highly resilient 'Berlin Wall' endgame setup neutralizing White's initiative.",
    "C84": "Closed Ruy Lopez: Rich positional maneuvering for control of central d4 and f5 squares.",
    "B20": "Sicilian Defense: Asymmetrical counter-attack fighting for the central c-file and queenside play.",
    "B90": "Sicilian Najdorf: High-octane tactical battlefield played by Fischer and Kasparov.",
    "B70": "Sicilian Dragon: Fierce sharp struggle with opposite-side castling and piece sacrifices.",
    "B22": "Sicilian Alapin: Solid positional response with 2.c3 establishing a classic pawn center.",
    "C00": "French Defense: Solid pawn chain e6/d5 preparing counter-punches against White's d4 center.",
    "C02": "French Advance: White locks the center with e5 while Black assaults the base with ...c5 and ...Qb6.",
    "B10": "Caro-Kann Defense: Rock-solid pawn structure preparing ...d5 without blocking the c8 bishop.",
    "B12": "Caro-Kann Advance: Sharp space-gaining line for White with dynamic piece counterplay for Black.",
    "D06": "Queen's Gambit: White offers the c4 flank pawn to establish complete central control with e4/d4.",
    "D30": "Queen's Gambit Declined: Classical solid response maintaining the d5 pawn fortress.",
    "D10": "Slav Defense: Sturdy defense keeping the c8 bishop's diagonal open while defending d5.",
    "D02": "London System: Dependable granite pawn pyramid with early Bf4, offering great safety.",
    "E60": "King's Indian Defense: Hypermodern dynamic setup with kingside pawn storm against White's center.",
    "E20": "Nimzo-Indian Defense: Black pins White's c3 knight with ...Bb4 to control the key e4 square.",
    "A10": "English Opening: Flank strategy controlling central d5 from c4 with immense flexibility.",
    "A04": "Réti Opening: Hypermodern flank pressure with 1.Nf3 delaying central commitment.",
    "B01": "Scandinavian Defense: Direct central assault 1...d5 opening files immediately.",
    "C30": "King's Gambit: Romantic era attacking sacrifice 1.e4 e5 2.f4 aiming directly for king checkmate.",
    "C44": "Scotch Game: Immediate central opening with 3.d4 freeing pieces for open tactical play.",
    "C25": "Vienna Game: Flexible system preparing an improved f4 strike or quiet bishop development.",
    "E00": "Catalan Opening: Combines Queen's Gambit pressure with long-diagonal kingside fianchetto Bg2.",
    "D80": "Grünfeld Defense: Black lets White take the center, then dismantles it with ...d5, ...c5, and ...Bg7.",
    "A56": "Benoni Defense: Dynamic asymmetric pawn structure featuring kingside tension and queenside expansion.",
    "A02": "Bird's Opening: Unorthodox flank attack 1.f4 staking early claims to the e5 square."
}

POPULAR_OPENING_SEQS = [
    ("Italian Game", "C50", "e4 e5 Nf3 Nc6 Bc4", "e4"),
    ("Italian Game: Giuoco Piano", "C53", "e4 e5 Nf3 Nc6 Bc4 Bc5", "e4"),
    ("Italian Game: Evans Gambit", "C51", "e4 e5 Nf3 Nc6 Bc4 Bc5 b4", "gambit"),
    ("Ruy Lopez (Spanish Opening)", "C60", "e4 e5 Nf3 Nc6 Bb5", "e4"),
    ("Ruy Lopez: Berlin Defense", "C65", "e4 e5 Nf3 Nc6 Bb5 Nf6", "defense"),
    ("Ruy Lopez: Morphy Defense", "C78", "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O", "e4"),
    ("Sicilian Defense", "B20", "e4 c5", "defense"),
    ("Sicilian Defense: Open Preparation", "B27", "e4 c5 Nf3", "e4"),
    ("Sicilian Defense: Najdorf", "B90", "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6", "defense"),
    ("Sicilian Defense: Dragon", "B70", "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 g6", "defense"),
    ("Sicilian Defense: Alapin", "B22", "e4 c5 c3", "e4"),
    ("French Defense", "C00", "e4 e6", "defense"),
    ("French Defense: Advance", "C02", "e4 e6 d4 d5 e5", "defense"),
    ("French Defense: Winawer", "C15", "e4 e6 d4 d5 Nc3 Bb4", "defense"),
    ("Caro-Kann Defense", "B10", "e4 c6", "defense"),
    ("Caro-Kann Defense: Advance", "B12", "e4 c6 d4 d5 e5", "defense"),
    ("Queen's Gambit", "D06", "d4 d5 c4", "d4"),
    ("Queen's Gambit Declined", "D30", "d4 d5 c4 e6", "defense"),
    ("Queen's Gambit Accepted", "D20", "d4 d5 c4 dxc4", "gambit"),
    ("Slav Defense", "D10", "d4 d5 c4 c6", "defense"),
    ("London System", "D02", "d4 d5 Nf3 Nf6 Bf4", "d4"),
    ("King's Indian Defense", "E60", "d4 Nf6 c4 g6", "defense"),
    ("King's Indian Defense: Classical", "E98", "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 Nf3 O-O Be2 e5 O-O Nc6 d5 Ne7", "defense"),
    ("Nimzo-Indian Defense", "E20", "d4 Nf6 c4 e6 Nc3 Bb4", "defense"),
    ("Grünfeld Defense", "D80", "d4 Nf6 c4 g6 Nc3 d5", "defense"),
    ("Catalan Opening", "E00", "d4 Nf6 c4 e6 g3", "d4"),
    ("English Opening", "A10", "c4", "flank"),
    ("English Opening: King's English", "A20", "c4 e5", "flank"),
    ("Réti Opening", "A04", "Nf3", "flank"),
    ("King's Gambit", "C30", "e4 e5 f4", "gambit"),
    ("Scotch Game", "C44", "e4 e5 Nf3 Nc6 d4", "e4"),
    ("Scandinavian Defense", "B01", "e4 d5", "defense"),
    ("Vienna Game", "C25", "e4 e5 Nc3", "e4")
]

class OpeningExplorerService:
    def __init__(self):
        self.openings: Dict[str, Dict[str, str]] = {}
        self.prefix_map: Dict[str, Dict[str, int]] = {}
        self.catalog: List[Dict[str, Any]] = []
        self._load_data()

    def _load_data(self):
        if os.path.exists(OPENINGS_FILE):
            try:
                with open(OPENINGS_FILE, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                self.openings = raw.get("openings", {})
            except Exception as e:
                logger.error(f"Error loading openings.json: {e}")

        # Build prefix map for instant lookup of next SAN moves & variation counts
        # prefix_name: for every move prefix, the shortest named line that starts with it
        self.prefix_name: Dict[str, Dict[str, str]] = {}
        for seq in self.openings:
            parts = seq.split()
            for i in range(len(parts)):
                prefix = " ".join(parts[:i])
                nxt = parts[i]
                if prefix not in self.prefix_map:
                    self.prefix_map[prefix] = {}
                self.prefix_map[prefix][nxt] = self.prefix_map[prefix].get(nxt, 0) + 1
            for i in range(1, len(parts) + 1):
                prefix = " ".join(parts[:i])
                cur = self.prefix_name.get(prefix)
                if cur is None or len(seq) < len(cur["_seq"]):
                    self.prefix_name[prefix] = {**self.openings[seq], "_seq": seq}

        # Build searchable catalog
        catalog_list = []
        # First add curated popular openings
        seen_seqs = set()
        for name, eco, seq, cat in POPULAR_OPENING_SEQS:
            seen_seqs.add(seq)
            catalog_list.append(self._format_catalog_entry(seq, eco, name, cat, is_popular=True))

        # Add remaining openings
        for seq, info in self.openings.items():
            if seq in seen_seqs:
                continue
            seen_seqs.add(seq)
            eco = info.get("eco", "A00")
            name = info.get("name", "Unknown Opening")
            cat = self._categorize(seq, name)
            catalog_list.append(self._format_catalog_entry(seq, eco, name, cat, is_popular=False))

        self.catalog = catalog_list

    def _categorize(self, seq: str, name: str) -> str:
        name_lower = name.lower()
        if "gambit" in name_lower:
            return "gambit"
        if "defense" in name_lower:
            return "defense"
        first = seq.split()[0] if seq else ""
        if first == "e4":
            return "e4"
        if first == "d4":
            return "d4"
        return "flank"

    BLACK_KEYWORDS = (
        "defense", "defence", "sicilian", "french", "caro-kann", "scandinavian", "pirc", "alekhine",
        "benoni", "benko", "grünfeld", "grunfeld", "indian", "dutch", "slav", "accepted", "declined",
        "philidor", "petrov", "petroff", "budapest", "modern", "owen", "nimzowitsch",
    )

    # Lines whose names say "Defense" but which are White's repertoire choice
    SIDE_OVERRIDES = {
        "Ruy Lopez: Morphy Defense": "white",
        "Sicilian Defense: Alapin": "white",
    }

    def _side(self, name: str) -> str:
        """Which colour's repertoire this opening belongs to: 'white' or 'black'."""
        if name in self.SIDE_OVERRIDES:
            return self.SIDE_OVERRIDES[name]
        n = name.lower()
        return "black" if any(k in n for k in self.BLACK_KEYWORDS) else "white"

    def _format_catalog_entry(self, seq: str, eco: str, name: str, cat: str, is_popular: bool = False) -> Dict[str, Any]:
        parts = seq.split()
        moves_formatted = []
        for i, m in enumerate(parts):
            if i % 2 == 0:
                moves_formatted.append(f"{i // 2 + 1}. {m}")
            else:
                moves_formatted.append(m)

        theme = STRATEGIC_THEMES.get(eco, "")
        if not theme:
            prefix3 = eco[:3]
            theme = STRATEGIC_THEMES.get(prefix3, f"{name}: Standard master opening theory.")

        return {
            "id": eco.lower() + "-" + "-".join(parts[:4]),
            "eco": eco,
            "name": name,
            "moves_str": " ".join(moves_formatted),
            "san_list": parts,
            "category": cat,
            "side": self._side(name),
            "description": theme,
            "is_popular": is_popular
        }

    def _read_polyglot(self, board: chess.Board) -> Dict[str, int]:
        weights: Dict[str, int] = {}
        for path, mult in [(MASTER_BOOK, 3), (KOMODO_BOOK, 1)]:
            if os.path.exists(path):
                try:
                    with chess.polyglot.open_reader(path) as reader:
                        for entry in reader.find_all(board):
                            san = board.san(entry.move)
                            weights[san] = weights.get(san, 0) + entry.weight * mult
                except Exception:
                    pass
        return weights

    def explore(self, fen: Optional[str] = None, history_san: Optional[List[str]] = None) -> Dict[str, Any]:
        history = list(history_san or [])
        board = chess.Board()

        # Replay history if provided
        for m in history:
            try:
                board.push_san(m)
            except Exception:
                break

        # Fallback to provided FEN if history was empty or mismatch
        if fen and (not history or board.fen() != fen):
            try:
                board = chess.Board(fen)
            except Exception:
                board = chess.Board()

        curr_seq = " ".join(history).strip()
        
        # 1. Determine Current Opening Info
        curr_opening = self.openings.get(curr_seq)
        if not curr_opening:
            # Match longest sub-sequence
            for i in range(len(history), 0, -1):
                sub = " ".join(history[:i])
                if sub in self.openings:
                    curr_opening = self.openings[sub]
                    break

        if not curr_opening:
            curr_opening = {"eco": "A00", "name": "Starting Position" if not history else "Exploratory Variation"}

        eco = curr_opening.get("eco", "A00")
        name = curr_opening.get("name", "Custom Position")
        description = STRATEGIC_THEMES.get(eco, STRATEGIC_THEMES.get(eco[:3], f"{name}: Strategic ideas and piece activity in this structure."))

        # 2. Find Candidate Moves
        poly_weights = self._read_polyglot(board)
        eco_candidates = self.prefix_map.get(curr_seq, {})

        # Collect all unique candidate SAN moves that are legal
        candidate_moves_map: Dict[str, Dict[str, Any]] = {}

        # Combine ECO book and Polyglot moves
        all_candidate_sans = set(eco_candidates.keys()) | set(poly_weights.keys())

        for san in all_candidate_sans:
            try:
                move = board.parse_san(san)
                if move not in board.legal_moves:
                    continue
            except Exception:
                continue

            uci = move.uci()
            var_count = eco_candidates.get(san, 0)
            poly_w = poly_weights.get(san, 0)
            total_weight = var_count * 2 + poly_w

            # Opening reached if this move is played
            next_seq = f"{curr_seq} {san}".strip()
            next_info = self.openings.get(next_seq) or self.prefix_name.get(next_seq)
            next_name = next_info.get("name", name) if next_info else name
            next_eco = next_info.get("eco", eco) if next_info else eco

            candidate_moves_map[san] = {
                "san": san,
                "uci": uci,
                "from_square": chess.square_name(move.from_square),
                "to_square": chess.square_name(move.to_square),
                "eco": next_eco,
                "variation_name": next_name,
                "weight": total_weight,
                "var_count": var_count,
            }

        # Sort by popularity (book weight) descending
        sorted_moves = sorted(candidate_moves_map.values(), key=lambda m: (-m["weight"], -m["var_count"]))

        # Share of total book weight at this position (0-100)
        total_w = sum(m["weight"] for m in sorted_moves) or 1
        for m in sorted_moves:
            m["popularity_pct"] = round(m["weight"] / total_w * 100, 1)

        return {
            "fen": board.fen(),
            "history_san": history,
            "turn": "white" if board.turn == chess.WHITE else "black",
            "ply": len(history),
            "opening": {
                "eco": eco,
                "name": name,
                "description": description,
                "is_book": len(sorted_moves) > 0
            },
            "candidate_moves": sorted_moves
        }

    def search(self, query: str = "", category: str = "all", limit: int = 50, side: str = "both") -> List[Dict[str, Any]]:
        q = (query or "").strip().lower()
        cat = (category or "all").lower()
        side = (side or "both").lower()

        results = []
        for item in self.catalog:
            # Filter category
            if cat != "all":
                if cat == "e4" and item["category"] != "e4":
                    continue
                elif cat == "d4" and item["category"] != "d4":
                    continue
                elif cat == "flank" and item["category"] != "flank":
                    continue
                elif cat == "gambit" and item["category"] != "gambit":
                    continue
                elif cat == "defense" and item["category"] != "defense":
                    continue

            if side in ("white", "black") and item["side"] != side:
                continue

            # Filter query
            if q:
                if (q not in item["name"].lower() and
                    q not in item["eco"].lower() and
                    q not in item["moves_str"].lower()):
                    continue

            results.append(item)
            if len(results) >= limit:
                break

        return results

    def get_popular(self, limit: int = 40, side: str = "both") -> List[Dict[str, Any]]:
        side = (side or "both").lower()
        return [
            e for e in self.catalog
            if e["is_popular"] and (side not in ("white", "black") or e["side"] == side)
        ][:limit]

# Global singleton
opening_explorer = OpeningExplorerService()
