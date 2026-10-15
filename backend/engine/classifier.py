import math
from typing import Dict, Any, Optional, List
import chess
from .tactics import detect_sacrifice, verify_tactical_followup, PIECE_VALUES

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
        "description": "A sound piece sacrifice with verified compensation."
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
        "description": "An engine recommendation with no evaluation loss."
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


def _grading_loss(win_loss, cp_loss, novice_weight, finite_scores):
    loss = win_loss * (1.0 - 0.7 * novice_weight)
    if finite_scores:
        loss = max(loss, min(cp_loss * 0.05, 15.0) * novice_weight)
    return loss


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
    is_recapture_move: bool = False,
    played_mate: Optional[int] = None,
    player_elo: Optional[int] = None
) -> Dict[str, Any]:
    """
    Grade practical winning-chance loss; centipawns remain diagnostic evidence.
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
    best_mate = top_moves[0].get('mate') if top_moves else None
    # shortcut: novice calibration from 11 supplied games; validate wider rating ranges before extending it.
    novice_weight = max(0.0, min(1.0, (1800 - player_elo) / 600)) if player_elo and player_elo > 0 else 0.0
    grading_loss = _grading_loss(win_loss, cp_loss, novice_weight, played_mate is None and best_mate is None)

    # A sacrifice needs its own continuation, not the best alternative's PV.
    played_info = next((entry for entry in top_moves if entry.get('move_uci') == played_move.uci()), None)
    second_best_win = top_moves[1].get('win_percent', 50.0) if len(top_moves) >= 2 else 50.0
    full_ranking = len(top_moves) >= 2 and all(entry.get('is_full_search', False) for entry in top_moves[:2])
    sound_sacrifice = (win_loss <= 2.0 and played_win_pct >= 50.0 or
                      win_loss * (1.0 - 0.7 * novice_weight) <= 5.0
                      and played_win_pct >= 75.0 and played_cp is not None and played_cp >= 250)
    already_winning = (full_ranking and second_best_win >= 97.0 or
                       best_mate is None and best_cp is not None and best_cp >= 1000)
    if (not is_recapture_move and sound_sacrifice and played_info
            and not already_winning):
        sacrifice = detect_sacrifice(board_before, board_after, played_move)
        if sacrifice:
            is_verified = verify_tactical_followup(
                board_after,
                board_before.turn,
                sacrifice,
                played_info,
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

    # Every alternative must fall below Good under the same grading model.
    if is_exact_best and not is_recapture_move and full_ranking:
        second_cp = top_moves[1].get('cp')
        second_cp_loss = max(0, best_cp - second_cp) if best_cp is not None and second_cp is not None else 0
        second_loss = _grading_loss(max(0.0, best_win_pct - second_best_win), second_cp_loss,
                                    novice_weight, best_mate is None and top_moves[1].get('mate') is None)
        critical = (best_win_pct >= 65.0 > second_best_win or
                    best_win_pct >= 40.0 > second_best_win)
        if best_win_pct - second_best_win >= 10.0 and second_loss > 5.0 and critical:
            return {
                "classification": MoveClassification.GREAT,
                **CLASSIFICATION_INFO[MoveClassification.GREAT],
                "win_loss": win_loss,
                "cp_loss": cp_loss
            }

    # Equal finite engine scores qualify too; rounded probabilities alone do not.
    if board_after.is_checkmate() or is_exact_best or (played_mate is None and best_cp is not None and
                         played_cp is not None and played_cp >= best_cp and win_loss == 0.0):
        return {
            "classification": MoveClassification.BEST,
            **CLASSIFICATION_INFO[MoveClassification.BEST],
            "win_loss": win_loss,
            "cp_loss": cp_loss
        }

    # Immediate mate remains decisive; a distant mate in an already bad position is a Mistake.
    if played_mate is not None and played_mate < 0 and best_win_pct > 5.0:
        mate_grade = (MoveClassification.BLUNDER if best_win_pct >= 40.0 or played_mate >= -3
                      else MoveClassification.MISTAKE)
        return {"classification": mate_grade,
                **CLASSIFICATION_INFO[mate_grade],
                "win_loss": win_loss, "cp_loss": cp_loss}

    # Retain decisive rook/queen losses and cheap forks even for novice ratings.
    decisive_loss = best_win_pct >= 80.0 and played_win_pct <= 30.0 and win_loss >= 20.0
    if decisive_loss:
        grading_loss = max(grading_loss, 20.0)
    if played_info and win_loss >= 20.0:
        line = played_info.get('pv_uci', [])
        replay = board_before.copy()
        start_material = sum(PIECE_VALUES[p.piece_type] * (1 if p.color == board_before.turn else -1)
                             for p in replay.piece_map().values())
        major_taken = False
        for index, uci in enumerate(line[:5]):
            try:
                step = chess.Move.from_uci(uci)
            except (ValueError, TypeError):
                break
            if step not in replay.legal_moves or index == 0 and step != played_move:
                break
            victim = replay.piece_at(step.to_square) if replay.is_capture(step) else None
            if index % 2 and victim and victim.color == board_before.turn and victim.piece_type in (chess.ROOK, chess.QUEEN):
                major_taken = True
            replay.push(step)
            if index == 1 and cp_loss >= 500 and replay.piece_at(step.to_square).piece_type == chess.PAWN:
                from .move_evidence import attacks
                targets = [replay.piece_at(square) for square in attacks(replay, step.to_square)
                           if replay.piece_at(square) and replay.piece_at(square).color == board_before.turn
                           and replay.piece_at(square).piece_type in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN)]
                if len(targets) >= 2:
                    grading_loss = max(grading_loss, 20.0)
                    decisive_loss = True
            if index >= 2 and index % 2 == 0 and major_taken:
                material = sum(PIECE_VALUES[p.piece_type] * (1 if p.color == board_before.turn else -1)
                               for p in replay.piece_map().values())
                if start_material - material >= 150:
                    grading_loss = max(grading_loss, 20.0)
                    decisive_loss = True

    # A Miss can waste a tactical win or the chance to recover an equal position.
    opportunity = (prev_was_opponent_blunder and best_win_pct >= 40.0 and played_win_pct <= 60.0
                   and (win_loss >= 15.0 or best_win_pct <= 55.0))
    best_move = chess.Move.from_uci(best_move_uci) if best_move_uci else None
    if best_move and best_move in board_before.legal_moves and board_before.is_capture(best_move):
        best_after = board_before.copy()
        victim = board_before.piece_at(best_move.to_square)
        best_after.push(best_move)
        gain = PIECE_VALUES.get(victim.piece_type, 0) if victim else 100
        if any(reply.to_square == best_move.to_square and best_after.is_capture(reply) for reply in best_after.legal_moves):
            gain -= PIECE_VALUES[best_after.piece_at(best_move.to_square).piece_type]
        from .move_evidence import attacks
        pawn_attack = (best_after.piece_at(best_move.to_square).piece_type == chess.PAWN and
                       any(best_after.piece_at(square) and best_after.piece_at(square).color != board_before.turn
                           and best_after.piece_at(square).piece_type in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN)
                           for square in attacks(best_after, best_move.to_square)))
        major_attack = any(best_after.piece_at(square) and best_after.piece_at(square).color != board_before.turn
                           and best_after.piece_at(square).piece_type in (chess.ROOK, chess.QUEEN)
                           for square in attacks(best_after, best_move.to_square))
        opportunity |= (gain >= 100 and played_move.to_square != best_move.to_square
                        and (50.0 <= best_win_pct and played_win_pct <= 55.0
                             or major_attack and prev_was_opponent_blunder) or pawn_attack)
    if opportunity and grading_loss >= 5.0 and not decisive_loss:
        return {"classification": MoveClassification.MISS, **CLASSIFICATION_INFO[MoveClassification.MISS],
                "win_loss": win_loss, "cp_loss": cp_loss, "grading_loss": grading_loss}

    # 5. EXCELLENT MOVE (✓)
    if grading_loss <= 2.0:
        return {
            "classification": MoveClassification.EXCELLENT,
            **CLASSIFICATION_INFO[MoveClassification.EXCELLENT],
            "win_loss": win_loss,
            "cp_loss": cp_loss, "grading_loss": grading_loss
        }

    # 6. GOOD MOVE (✓)
    if grading_loss <= 5.0:
        return {
            "classification": MoveClassification.GOOD,
            **CLASSIFICATION_INFO[MoveClassification.GOOD],
            "win_loss": win_loss,
            "cp_loss": cp_loss, "grading_loss": grading_loss
        }

    # 9. BLUNDER (??)
    # A finite decline that stays winning or starts already bad is at most a Mistake; new mate was checked above.
    if grading_loss >= 20.0 and best_win_pct >= 40.0 and played_win_pct < 65.0:
        return {
            "classification": MoveClassification.BLUNDER,
            **CLASSIFICATION_INFO[MoveClassification.BLUNDER],
            "win_loss": win_loss,
            "cp_loss": cp_loss, "grading_loss": grading_loss
        }

    # Published loss cutoffs; the probability model remains an approximation.
    if grading_loss >= 10.0:
        return {
            "classification": MoveClassification.MISTAKE,
            **CLASSIFICATION_INFO[MoveClassification.MISTAKE],
            "win_loss": win_loss,
            "cp_loss": cp_loss, "grading_loss": grading_loss
        }

    # 11. INACCURACY (?!) Fallback
    return {
        "classification": MoveClassification.INACCURACY,
        **CLASSIFICATION_INFO[MoveClassification.INACCURACY],
        "win_loss": win_loss,
        "cp_loss": cp_loss, "grading_loss": grading_loss
    }

def calculate_move_accuracy(win_loss: float, cp_loss: int = 0, classification: Optional[str] = None) -> float:
    """
    Continuous winning-chance accuracy, without arbitrary penalties for tier names.
    """
    if classification in [MoveClassification.BOOK, MoveClassification.FORCED, MoveClassification.BRILLIANT, MoveClassification.GREAT, MoveClassification.BEST]:
        return 100.0
    try:
        raw = 103.1668 * math.exp(-0.04354 * max(0.0, win_loss)) - 3.1669
        return round(max(0.0, min(100.0, raw)), 1)
    except OverflowError:
        return 0.0

def calculate_game_accuracy(move_accuracies: List[float], cp_losses: Optional[List[int]] = None) -> float:
    """Mean move accuracy, excluding forced moves in the caller."""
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
    Estimates game performance rating from ChessTutor's move accuracy.
    Context-aware when player/opponent Elo ratings are available from PGN headers.
    This heuristic is not Chess.com's proprietary performance calculation.
    """
    if player_elo and player_elo > 0:
        base_elo = float(player_elo)
        opp_factor = (float(opp_elo) - base_elo) * 0.15 if (opp_elo and opp_elo > 0) else 0.0

        # Estimated baseline accuracy curve:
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

        # Keep the estimate within the supported rating range.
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
