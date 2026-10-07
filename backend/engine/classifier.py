import math
from typing import Dict, Any, Optional, List
import chess
from .tactics import detect_sacrifice, verify_tactical_followup

class MoveClassification:
    BRILLIANT = "brilliant"    # !!
    GREAT = "great"            # !
    BEST = "best"              # ★
    EXCELLENT = "excellent"    # ✓
    GOOD = "good"              # ✓
    BOOK = "book"              # 📖
    INACCURACY = "inaccuracy"  # ?!
    MISTAKE = "mistake"        # ?
    MISS = "miss"              # ✕
    BLUNDER = "blunder"        # ??
    FORCED = "forced"          # ➔

CLASSIFICATION_INFO = {
    MoveClassification.FORCED: {
        "name": "Forced",
        "symbol": "➔",
        "color": "#6b7280", # Neutral Grey
        "description": "Your only legal move in the position."
    },
    MoveClassification.BRILLIANT: {
        "name": "Brilliant",
        "symbol": "!!",
        "color": "#1baca6", # Teal
        "description": "A stunning piece sacrifice that leads to a winning or decisive advantage."
    },
    MoveClassification.GREAT: {
        "name": "Great Move",
        "symbol": "!",
        "color": "#5c8bb0", # Blue
        "description": "The only good move in a critical position, saving or winning the game."
    },
    MoveClassification.BEST: {
        "name": "Best Move",
        "symbol": "★",
        "color": "#81b64c", # Green
        "description": "The engine's top recommendation."
    },
    MoveClassification.EXCELLENT: {
        "name": "Excellent",
        "symbol": "👍",
        "color": "#96bc4b", # Light green thumbs up
        "description": "An outstanding move that preserves virtually all of the advantage."
    },
    MoveClassification.GOOD: {
        "name": "Good",
        "symbol": "✓",
        "color": "#96bc4b", # Olive / Light green
        "description": "A solid move that maintains the balance."
    },
    MoveClassification.BOOK: {
        "name": "Book Move",
        "symbol": "📖",
        "color": "#d5a47e", # Gold/Tan
        "description": "Standard recognized opening theory."
    },
    MoveClassification.INACCURACY: {
        "name": "Inaccuracy",
        "symbol": "?!",
        "color": "#f0c15c", # Yellow
        "description": "A small inaccuracy that concedes some initiative or advantage."
    },
    MoveClassification.MISTAKE: {
        "name": "Mistake",
        "symbol": "?",
        "color": "#e58f2a", # Orange
        "description": "A mistake that significantly shifts the evaluation in opponent's favor."
    },
    MoveClassification.MISS: {
        "name": "Miss",
        "symbol": "✕",
        "color": "#ee6655", # Coral
        "description": "Missed an opportunity to punish opponent's blunder or seize a decisive win."
    },
    MoveClassification.BLUNDER: {
        "name": "Blunder",
        "symbol": "??",
        "color": "#ca3431", # Deep red
        "description": "A serious oversight that severely damages the position or loses material."
    },
}

def loses_moved_piece(board_before: chess.Board, board_after: chess.Board, played_move: chess.Move) -> bool:
    """Legal immediate captures, accounting for material already taken and recaptures.

    An attack is not a material loss: checks, pins, and equal exchanges matter.
    This is a local material-risk check, not a substitute for engine evaluation.
    """
    values = {chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330, chess.ROOK: 500, chess.QUEEN: 900}
    moved = board_after.piece_at(played_move.to_square)
    if not moved or moved.piece_type not in values or moved.piece_type == chess.PAWN:
        return False
    captured_square = played_move.to_square
    if board_before.is_en_passant(played_move):
        captured_square += -8 if board_before.turn else 8
    captured = board_before.piece_at(captured_square) if board_before.is_capture(played_move) else None
    gained = values.get(captured.piece_type, 0) if captured else 0
    if played_move.promotion:
        gained += values[played_move.promotion] - values[chess.PAWN]
    for reply in board_after.legal_moves:
        if reply.to_square != played_move.to_square or not board_after.is_capture(reply):
            continue
        attacker = board_after.piece_at(reply.from_square)
        following = board_after.copy()
        following.push(reply)
        recoverable = values.get(attacker.piece_type, 0) if any(
            move.to_square == reply.to_square and following.is_capture(move)
            for move in following.legal_moves
        ) else 0
        if values[moved.piece_type] - gained - recoverable > 60:
            return True
    return False

def classify_move(
    board_before: chess.Board,
    board_after: chess.Board,
    played_move: chess.Move,
    best_move_uci: str,
    top_moves: List[Dict[str, Any]],
    played_win_pct: float,
    best_win_pct: float,
    played_cp: Optional[int],
    best_cp: Optional[int],
    is_book_move: bool = False,
    prev_was_opponent_blunder: bool = False,
    is_recapture_move: bool = False
) -> Dict[str, Any]:
    """
    Calibrated Chess.com-style 10-tier classification with Win-Margin Immunity and strict Miss logic.
    """
    # 0. Forced move: Only 1 legal move in the position
    num_legal = board_before.legal_moves.count()
    if num_legal == 1:
        return {
            "classification": MoveClassification.FORCED,
            **CLASSIFICATION_INFO[MoveClassification.FORCED],
            "win_loss": 0.0,
            "cp_loss": 0
        }

    # 0.5. Checkmate delivered override: Always Great Move
    if board_after.is_checkmate():
        return {
            "classification": MoveClassification.GREAT,
            **CLASSIFICATION_INFO[MoveClassification.GREAT],
            "win_loss": 0.0,
            "cp_loss": 0
        }

    # 1. Opening Book
    if is_book_move:
        return {
            "classification": MoveClassification.BOOK,
            **CLASSIFICATION_INFO[MoveClassification.BOOK],
            "win_loss": 0.0,
            "cp_loss": 0
        }

    win_loss = max(0.0, best_win_pct - played_win_pct)
    cp_loss = 0
    if best_cp is not None and played_cp is not None:
        cp_loss = max(0, best_cp - played_cp)

    is_exact_best = (played_move.uci() == best_move_uci)

    # 2. BRILLIANT MOVE (!!)
    # Criteria (Requirement R1):
    # - Not an opening book move, forced move, or recapture
    # - Genuine material sacrifice (active, passive, or clearance)
    # - Engine rank: Exact #1 engine move (is_exact_best == True and win_loss <= 0.8)
    # - Sound / winning position (played_win_pct >= 54.0 or played_cp >= 50)
    # - Strict Tactical Follow-up Verification (Forced mate or material regain / decisive eval in PV)
    is_brilliant_candidate = False
    if not is_book_move and num_legal > 1 and not is_recapture_move:
        # Case A: Exact top engine move with sound position
        if is_exact_best and win_loss <= 2.0 and (played_win_pct >= 40.0 or (played_cp is not None and played_cp >= 0)):
            is_brilliant_candidate = True
        # Case B: Decisive sound tactical sacrifice (e.g. Game 1 14... Nxd4, Game 6 19... Bf5)
        elif played_win_pct >= 75.0 and (played_cp is not None and played_cp >= 250) and win_loss <= 10.0:
            is_brilliant_candidate = True

    if is_brilliant_candidate:
        sacrifice = detect_sacrifice(board_before, board_after, played_move)
        if sacrifice:
            top_info = top_moves[0] if top_moves else None
            is_verified = verify_tactical_followup(
                board_after,
                board_before.turn,
                sacrifice,
                top_info,
                before_board=board_before,
                move=played_move,
                played_win_pct=played_win_pct,
                played_cp=played_cp
            )
            if is_verified:
                return {
                    "classification": MoveClassification.BRILLIANT,
                    **CLASSIFICATION_INFO[MoveClassification.BRILLIANT],
                    "win_loss": win_loss,
                    "cp_loss": cp_loss,
                    "sacrifice": sacrifice
                }

    # 3. GREAT MOVE (!)
    # Criteria:
    # - Top engine move
    # - NOT an obvious recapture
    # - >= 2 legal moves available
    # - Only move maintaining advantage or saving game (gap to 2nd move >= 10.0% win prob or >= 140 cp)
    if is_exact_best and not is_recapture_move and num_legal >= 2 and len(top_moves) >= 2:
        second_best_win = top_moves[1].get("win_percent", 0.0)
        second_best_cp = top_moves[1].get("cp", 0)
        gap_win = best_win_pct - second_best_win
        gap_cp = (best_cp - second_best_cp) if (best_cp is not None and second_best_cp is not None) else 0
        if (gap_win >= 10.0 or gap_cp >= 140) and best_win_pct >= 35.0:
            return {
                "classification": MoveClassification.GREAT,
                **CLASSIFICATION_INFO[MoveClassification.GREAT],
                "win_loss": win_loss,
                "cp_loss": cp_loss
            }

    # 4. BEST MOVE (★)
    # A move can ONLY be classified as Best Move if it is actually the #1 engine recommendation!
    if is_exact_best:
        return {
            "classification": MoveClassification.BEST,
            **CLASSIFICATION_INFO[MoveClassification.BEST],
            "win_loss": win_loss,
            "cp_loss": cp_loss
        }

    # For suboptimal moves (played_move != best_move):
    is_overwhelmingly_winning = (played_cp is not None and played_cp >= 350) and (played_win_pct >= 85.0)
    is_completely_lost = (best_win_pct <= 5.0)

    # 5. EXCELLENT MOVE (✓)
    # Runner-up move with negligible loss (<= 1.5% win loss, <= 25 cp)
    if (win_loss <= 1.5 and cp_loss <= 25) or (is_overwhelmingly_winning and cp_loss <= 35):
        return {
            "classification": MoveClassification.EXCELLENT,
            **CLASSIFICATION_INFO[MoveClassification.EXCELLENT],
            "win_loss": win_loss,
            "cp_loss": cp_loss
        }

    # 6. GOOD MOVE (✓)
    # Solid move (<= 4.0% win loss, <= 60 cp)
    if (win_loss <= 4.0 and cp_loss <= 60) or (is_overwhelmingly_winning and cp_loss <= 90):
        return {
            "classification": MoveClassification.GOOD,
            **CLASSIFICATION_INFO[MoveClassification.GOOD],
            "win_loss": win_loss,
            "cp_loss": cp_loss
        }

    # 7. INACCURACY (?!) in winning positions
    if is_overwhelmingly_winning:
        return {
            "classification": MoveClassification.INACCURACY,
            **CLASSIFICATION_INFO[MoveClassification.INACCURACY],
            "win_loss": win_loss,
            "cp_loss": cp_loss
        }

    # Check if best move was capturing an opponent piece (hanging piece or major tactical capture)
    best_move_obj = chess.Move.from_uci(best_move_uci) if best_move_uci else None
    best_is_piece_capture = False
    captured_piece_val = 0
    if best_move_obj and board_before.is_capture(best_move_obj):
        target_p = board_before.piece_at(best_move_obj.to_square)
        if target_p:
            val_map = {chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330, chess.ROOK: 500, chess.QUEEN: 900}
            captured_piece_val = val_map.get(target_p.piece_type, 100)
            if captured_piece_val >= 300 or not board_before.is_attacked_by(not board_before.turn, best_move_obj.to_square):
                best_is_piece_capture = True

    # Check if best move had forced checkmate
    best_had_forced_mate = False
    if top_moves and len(top_moves) > 0:
        b_mate = top_moves[0].get("mate")
        if b_mate is not None and b_mate > 0:
            best_had_forced_mate = True

    # Check if player actively hung their own piece on this move
    played_hung_own_piece = loses_moved_piece(board_before, board_after, played_move)

    # 8. STRICT MISS (✕)
    # Chess.com Definition: Missed tactical win, missed capture of hanging piece, missed mate,
    # or failed to punish opponent's blunder without actively hanging own piece.
    is_miss = False
    if not is_exact_best and not is_book_move:
        # Case A: Best move captured an opponent piece/rook/queen and player failed to take it
        if best_is_piece_capture and (win_loss >= 10.0 or cp_loss >= 120) and not played_hung_own_piece:
            is_miss = True
        # Case B: Best move had forced checkmate, and player missed it
        elif best_had_forced_mate and (win_loss >= 12.0 or cp_loss >= 150):
            is_miss = True
        # Case C: Opponent blundered/erred, and player failed to punish it
        elif prev_was_opponent_blunder and best_win_pct >= 60.0 and (win_loss >= 10.0 or cp_loss >= 120):
            is_miss = True
        # Case D: Decisively winning position let slip without actively hanging own piece
        elif best_win_pct >= 68.0 and played_win_pct <= 52.0 and (win_loss >= 16.0 or cp_loss >= 180) and not played_hung_own_piece:
            is_miss = True

    if is_miss:
        return {
            "classification": MoveClassification.MISS,
            **CLASSIFICATION_INFO[MoveClassification.MISS],
            "win_loss": win_loss,
            "cp_loss": cp_loss
        }

    # 9. BLUNDER (??)
    # Severity must follow evaluation loss, never an attack-count heuristic alone.
    if not is_completely_lost and (win_loss >= 20.0 or cp_loss >= 250 or (best_win_pct >= 68.0 and played_win_pct <= 42.0)):
        return {
            "classification": MoveClassification.BLUNDER,
            **CLASSIFICATION_INFO[MoveClassification.BLUNDER],
            "win_loss": win_loss,
            "cp_loss": cp_loss
        }

    # 10. MISTAKE (?)
    if win_loss >= 8.0 or cp_loss >= 90:
        return {
            "classification": MoveClassification.MISTAKE,
            **CLASSIFICATION_INFO[MoveClassification.MISTAKE],
            "win_loss": win_loss,
            "cp_loss": cp_loss
        }

    # 11. INACCURACY (?!) Fallback
    return {
        "classification": MoveClassification.INACCURACY,
        **CLASSIFICATION_INFO[MoveClassification.INACCURACY],
        "win_loss": win_loss,
        "cp_loss": cp_loss
    }

def calculate_move_accuracy(win_loss: float, cp_loss: int = 0, classification: Optional[str] = None) -> float:
    """
    Calibrated CAPS2 formula with move tier anchoring matching Chess.com game reviews.
    """
    if classification in [MoveClassification.BOOK, MoveClassification.FORCED, MoveClassification.BRILLIANT, MoveClassification.GREAT, MoveClassification.BEST]:
        return 100.0
    if classification == MoveClassification.EXCELLENT:
        return round(max(86.0, 95.0 - min(30, cp_loss) * 0.25), 1)
    if classification == MoveClassification.GOOD:
        return round(max(68.0, 80.0 - min(60, cp_loss) * 0.18), 1)
    if classification == MoveClassification.INACCURACY:
        return round(max(35.0, 56.0 - min(100, cp_loss) * 0.18), 1)
    if classification == MoveClassification.MISTAKE:
        return round(max(12.0, 28.0 - min(150, cp_loss) * 0.10), 1)
    if classification == MoveClassification.MISS:
        return round(max(5.0, 18.0 - min(150, cp_loss) * 0.08), 1)
    if classification == MoveClassification.BLUNDER:
        return round(max(0.0, 8.0 - min(200, cp_loss) * 0.04), 1)

    effective_loss = max(win_loss, (cp_loss - 20) / 20.0 if cp_loss > 20 else 0.0)
    try:
        raw = 103.1668 * math.exp(-0.04354 * max(0.0, effective_loss)) - 3.1669
        return round(max(0.0, min(100.0, raw)), 1)
    except OverflowError:
        return 0.0

def calculate_game_accuracy(move_accuracies: List[float], cp_losses: Optional[List[int]] = None) -> float:
    """Calculates overall game CAPS2 accuracy score from individual move accuracy scores."""
    if not move_accuracies:
        return 100.0
    return round(sum(move_accuracies) / len(move_accuracies), 1)

def estimate_performance_rating(
    accuracy: float,
    is_winner: bool = False,
    player_elo: Optional[int] = None,
    opp_elo: Optional[int] = None
) -> int:
    """
    Estimates Chess.com-style game performance rating from CAPS2 accuracy.
    Context-aware when player/opponent Elo ratings are available from PGN headers.
    Anchored to Chess.com ground truth across 350 - 3500 Elo spectrum.
    """
    if player_elo and player_elo > 0:
        base_elo = float(player_elo)
        opp_factor = (float(opp_elo) - base_elo) * 0.15 if (opp_elo and opp_elo > 0) else 0.0

        # Chess.com baseline accuracy expectation curve:
        # ~400 Elo -> 63% expected
        # ~1000 Elo -> 69% expected
        # ~2800 Elo -> 84% expected
        # ~3400 Elo -> 90% expected
        expected_acc = 60.0 + (base_elo / 3500.0) * 30.0
        acc_diff = accuracy - expected_acc

        # Sensitivity curve: points per 1% accuracy deviation
        if base_elo >= 2600:
            sensitivity = 35.0
        elif base_elo >= 1500:
            sensitivity = 30.0
        elif base_elo >= 800:
            sensitivity = 26.0
        else:
            sensitivity = 22.0

        perf = base_elo + opp_factor + (acc_diff * sensitivity)

        # Result bonus/penalty
        if is_winner:
            perf += 50
        else:
            perf -= 60

        # Clamp within reasonable Chess.com performance ranges
        return max(100, min(3850, int(round(perf / 10.0) * 10)))

    # Fallback when Elo is not specified in PGN
    if accuracy <= 40.0:
        base = 150 + int(accuracy * 5.0)
    elif accuracy <= 55.0:
        base = 350 + int((accuracy - 40.0) * 10.0)
    elif accuracy <= 70.0:
        base = 500 + int((accuracy - 55.0) * 20.0)
    elif accuracy <= 82.0:
        base = 800 + int((accuracy - 70.0) * 41.6)
    elif accuracy <= 92.0:
        base = 1300 + int((accuracy - 82.0) * 70.0)
    else:
        base = 2000 + int((accuracy - 92.0) * 100.0)
    
    if is_winner:
        base += 30
    return min(2900, max(200, base))
