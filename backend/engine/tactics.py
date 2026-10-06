import chess
from typing import Dict, List, Optional, Tuple, Any

PIECE_VALUES = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 330,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 20000,
}

PIECE_NAMES = {
    chess.PAWN: "pawn",
    chess.KNIGHT: "knight",
    chess.BISHOP: "bishop",
    chess.ROOK: "rook",
    chess.QUEEN: "queen",
    chess.KING: "king",
}

def square_name(sq: chess.Square) -> str:
    return chess.square_name(sq)

def get_hanging_pieces(board: chess.Board, color: chess.Color) -> List[Dict[str, Any]]:
    """Detects hanging (unprotected or under-defended) pieces for a given color."""
    hanging = []
    enemy = not color
    for sq in chess.SQUARES:
        piece = board.piece_at(sq)
        if piece and piece.color == color and piece.piece_type != chess.KING:
            attackers = list(board.attackers(enemy, sq))
            if attackers:
                defenders = list(board.attackers(color, sq))
                val = PIECE_VALUES[piece.piece_type]
                min_attacker_val = min(PIECE_VALUES[board.piece_at(a).piece_type] for a in attackers if board.piece_at(a))
                
                if len(defenders) == 0:
                    hanging.append({
                        "square": square_name(sq),
                        "piece": PIECE_NAMES[piece.piece_type],
                        "value": val,
                        "reason": "unprotected",
                        "attacker": PIECE_NAMES[board.piece_at(attackers[0]).piece_type],
                        "attacker_square": square_name(attackers[0])
                    })
                elif min_attacker_val < val:
                    hanging.append({
                        "square": square_name(sq),
                        "piece": PIECE_NAMES[piece.piece_type],
                        "value": val,
                        "reason": f"attacked by a lower value {PIECE_NAMES[board.piece_at(attackers[0]).piece_type]}",
                        "attacker": PIECE_NAMES[board.piece_at(attackers[0]).piece_type],
                        "attacker_square": square_name(attackers[0])
                    })
                elif len(attackers) > len(defenders):
                    hanging.append({
                        "square": square_name(sq),
                        "piece": PIECE_NAMES[piece.piece_type],
                        "value": val,
                        "reason": "under-defended",
                        "attacker": PIECE_NAMES[board.piece_at(attackers[0]).piece_type],
                        "attacker_square": square_name(attackers[0])
                    })
    return hanging

def find_forks(board: chess.Board, color: chess.Color) -> List[Dict[str, Any]]:
    """Detects if color has any pieces executing a double attack (fork)."""
    forks = []
    enemy = not color
    for sq in chess.SQUARES:
        piece = board.piece_at(sq)
        if piece and piece.color == color:
            attacks = board.attacks(sq)
            targets = []
            for target_sq in attacks:
                target_piece = board.piece_at(target_sq)
                if target_piece and target_piece.color == enemy:
                    t_val = PIECE_VALUES[target_piece.piece_type]
                    my_val = PIECE_VALUES[piece.piece_type]
                    if target_piece.piece_type == chess.KING or t_val >= my_val or len(board.attackers(enemy, target_sq)) == 0:
                        targets.append({
                            "square": square_name(target_sq),
                            "piece": PIECE_NAMES[target_piece.piece_type],
                            "is_king": target_piece.piece_type == chess.KING
                        })
            if len(targets) >= 2:
                forks.append({
                    "forking_piece": PIECE_NAMES[piece.piece_type],
                    "square": square_name(sq),
                    "targets": targets
                })
    return forks

def find_pins(board: chess.Board, color: chess.Color) -> List[Dict[str, Any]]:
    """Finds pins on color's pieces created by opponent."""
    pins = []
    enemy = not color
    for sq in chess.SQUARES:
        piece = board.piece_at(sq)
        if piece and piece.color == color and piece.piece_type != chess.KING:
            if board.is_pinned(color, sq):
                pins.append({
                    "pinned_piece": PIECE_NAMES[piece.piece_type],
                    "square": square_name(sq),
                    "pinned_to": "king"
                })
    return pins

def is_recapture(before_board: chess.Board, move: chess.Move) -> bool:
    """Checks if move is an immediate recapture on the square the opponent just captured on."""
    if not before_board.is_capture(move):
        return False
    if len(before_board.move_stack) < 1:
        return False
    prev_move = before_board.peek()
    if move.to_square != prev_move.to_square:
        return False
    b_prev = before_board.copy()
    prev_move = b_prev.pop()
    was_prev_capture = b_prev.is_capture(prev_move)
    return was_prev_capture

def detect_sacrifice(before_board: chess.Board, after_board: chess.Board, move: chess.Move) -> Optional[Dict[str, Any]]:
    """
    Detects genuine material sacrifices:
    1. Active sacrifice: The moved piece lands on a legally capturable square with net material loss >= 150 cp.
    2. Exchange sacrifice: An unprotected rook traded for a minor piece.
    3. Passive sacrifice: A valuable piece (>= 300 cp) deliberately left en prise (newly threatened on opponent's
       previous move or unshielded by current move).
    4. Clearance sacrifice: Piece vacates a ray to parry an immediate checkmate threat.
    Excludes king moves, in-check evasions, routine trades, and recaptures.
    """
    # 0. Recaptures, King moves, and in-check evasions cannot be sacrifices
    if is_recapture(before_board, move):
        return None
    piece = before_board.piece_at(move.from_square)
    if not piece or piece.piece_type == chess.KING:
        return None
    if before_board.is_check():
        return None

    color = piece.color
    enemy = not color
    to_sq = move.to_square
    captured_piece = before_board.piece_at(to_sq)
    moved_val = PIECE_VALUES.get(piece.piece_type, 0)
    cap_val = PIECE_VALUES.get(captured_piece.piece_type, 0) if captured_piece else 0

    legal_caps_to_sq = [m for m in after_board.legal_moves if m.to_square == to_sq and after_board.is_capture(m)]
    my_defenders = list(after_board.attackers(color, to_sq))

    # 1. Active piece sacrifice (Knight, Bishop, Rook, Queen)
    if legal_caps_to_sq and moved_val >= 300:
        min_enemy_val = min(
            PIECE_VALUES[after_board.piece_at(m.from_square).piece_type]
            for m in legal_caps_to_sq
            if after_board.piece_at(m.from_square)
        )
        if len(my_defenders) == 0 and (moved_val - cap_val) >= 150:
            return {
                "type": "piece_sacrifice",
                "sacrificed_piece": PIECE_NAMES[piece.piece_type],
                "square": square_name(to_sq),
                "square_index": to_sq,
                "net_loss": moved_val - cap_val,
                "is_active": True
            }
        elif min_enemy_val < moved_val and (moved_val - cap_val) >= 150:
            return {
                "type": "piece_sacrifice",
                "sacrificed_piece": PIECE_NAMES[piece.piece_type],
                "square": square_name(to_sq),
                "square_index": to_sq,
                "net_loss": moved_val - cap_val,
                "is_active": True
            }

    # 2. Exchange sacrifice: Rook for minor piece unprotected
    if piece.piece_type == chess.ROOK and captured_piece and captured_piece.piece_type in [chess.KNIGHT, chess.BISHOP]:
        if legal_caps_to_sq and len(my_defenders) == 0:
            return {
                "type": "exchange_sacrifice",
                "sacrificed_piece": "rook for minor piece",
                "square": square_name(to_sq),
                "square_index": to_sq,
                "net_loss": 180,
                "is_active": True
            }

    # 3. Passive sacrifice: Friendly piece (val >= 300) deliberately left hanging elsewhere
    if len(before_board.move_stack) >= 1:
        prev_move = before_board.peek()
        b_prev = None
        if len(before_board.move_stack) >= 2:
            b_prev = before_board.copy()
            b_prev.pop()

        legal_opponent_caps = {m.to_square for m in after_board.legal_moves if after_board.is_capture(m)}
        candidate_squares = [s for s in chess.SQUARES if s != to_sq and s in legal_opponent_caps]
        candidate_squares.sort(
            key=lambda s: PIECE_VALUES.get(after_board.piece_at(s).piece_type, 0) if after_board.piece_at(s) else 0,
            reverse=True
        )

        for sq in candidate_squares:
            p = after_board.piece_at(sq)
            if p and p.color == color and p.piece_type in [chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT]:
                val = PIECE_VALUES[p.piece_type]
                sq_legal_caps = [m for m in after_board.legal_moves if m.to_square == sq and after_board.is_capture(m)]
                if not sq_legal_caps:
                    continue
                sq_defenders = list(after_board.attackers(color, sq))
                min_sq_attacker_val = min(
                    PIECE_VALUES[after_board.piece_at(m.from_square).piece_type]
                    for m in sq_legal_caps
                    if after_board.piece_at(m.from_square)
                )

                is_hanging = (len(sq_defenders) == 0 and val >= 300) or (min_sq_attacker_val < val and (val - min_sq_attacker_val) >= 200)
                if not is_hanging:
                    continue

                # Verify DELIBERATENESS (must be newly en prise, not a lingering hanging piece)
                was_newly_threatened = False
                if sq in before_board.attacks(prev_move.to_square):
                    was_newly_threatened = True
                elif prev_move.from_square is not None:
                    for att_sq in before_board.attackers(enemy, sq):
                        if chess.between(att_sq, sq) & chess.BB_SQUARES[prev_move.from_square]:
                            was_newly_threatened = True
                            break
                if not was_newly_threatened and b_prev is not None:
                    if len(b_prev.attackers(enemy, sq)) == 0 and len(before_board.attackers(enemy, sq)) > 0:
                        was_newly_threatened = True

                # Threat created before intervening player check
                if not was_newly_threatened and len(before_board.move_stack) >= 3 and b_prev is not None:
                    if b_prev.is_check():
                        b_prev2 = b_prev.copy()
                        b_prev2.pop()
                        if len(b_prev2.move_stack) >= 1:
                            b_prev3 = b_prev2.copy()
                            m_opp_threat = b_prev3.pop()
                            if sq in b_prev2.attacks(m_opp_threat.to_square):
                                was_newly_threatened = True

                was_unshielded = False
                if move.from_square in before_board.attackers(color, sq):
                    was_unshielded = True
                else:
                    for att_m in sq_legal_caps:
                        if chess.between(att_m.from_square, sq) & chess.BB_SQUARES[move.from_square]:
                            was_unshielded = True
                            break

                if was_newly_threatened or was_unshielded:
                    net_loss = val if len(sq_defenders) == 0 else (val - min_sq_attacker_val)
                    net_loss -= cap_val
                    if net_loss < 150:
                        continue
                    return {
                        "type": "hanging_piece_sacrifice",
                        "sacrificed_piece": PIECE_NAMES[p.piece_type],
                        "square": square_name(sq),
                        "square_index": sq,
                        "net_loss": net_loss,
                        "is_active": False
                    }

    # 4. Clearance / Defensive deflection sacrifice: Minor/Major piece vacates a ray to parry an immediate mate threat
    if len(before_board.move_stack) >= 1 and not before_board.is_check() and moved_val >= 300:
        b_flip = before_board.copy()
        b_flip.turn = enemy
        mate_threats = []
        for m in b_flip.legal_moves:
            b_flip.push(m)
            if b_flip.is_checkmate():
                mate_threats.append(m)
            b_flip.pop()

        if mate_threats:
            for m_threat in mate_threats:
                mate_sq = m_threat.to_square
                for defender_sq in chess.SQUARES:
                    p_def = after_board.piece_at(defender_sq)
                    if p_def and p_def.color == color and defender_sq != to_sq:
                        ray = chess.between(defender_sq, mate_sq)
                        if ray & chess.BB_SQUARES[move.from_square]:
                            # Moving from move.from_square cleared the ray for p_def to defend mate_sq
                            mate_still_possible = False
                            for m2 in after_board.legal_moves:
                                if m2.to_square == mate_sq:
                                    after_board.push(m2)
                                    if after_board.is_checkmate():
                                        mate_still_possible = True
                                    after_board.pop()
                                    if mate_still_possible:
                                        break
                            if not mate_still_possible:
                                return {
                                    "type": "clearance_sacrifice",
                                    "sacrificed_piece": PIECE_NAMES[piece.piece_type],
                                    "square": square_name(to_sq),
                                    "square_index": to_sq,
                                    "net_loss": moved_val,
                                    "is_active": False
                                }

    return None

def verify_tactical_followup(*args, **kwargs) -> bool:
    """
    Verifies Requirement R1.4:
    The sacrifice must lead to forced checkmate OR material regained / decisive advantage (>= +3.0)
    in the PV or following opponent acceptance.

    Supports both signatures:
    Signature 1 (PROJECT.md / DISPATCH.md):
        verify_tactical_followup(board_after, played_color, sacrifice, top_move_eval, ...)
    Signature 2 (report_r1.md / survey):
        verify_tactical_followup(before_board, after_board, move, sacrifice, top_move_info, played_win_pct, played_cp)
    """
    before_board = None
    after_board = None
    move = None
    sacrifice = None
    top_move_eval = None
    played_win_pct = None
    played_cp = None
    played_color = None

    if len(args) >= 2 and isinstance(args[0], chess.Board) and isinstance(args[1], chess.Board):
        before_board = args[0]
        after_board = args[1]
        move = args[2] if len(args) > 2 else kwargs.get("move")
        sacrifice = args[3] if len(args) > 3 else kwargs.get("sacrifice")
        top_move_eval = args[4] if len(args) > 4 else kwargs.get("top_move_eval") or kwargs.get("top_move_info")
        played_win_pct = args[5] if len(args) > 5 else kwargs.get("played_win_pct")
        played_cp = args[6] if len(args) > 6 else kwargs.get("played_cp")
        played_color = before_board.turn
    elif len(args) >= 1 and isinstance(args[0], chess.Board):
        after_board = args[0]
        played_color = args[1] if len(args) > 1 else kwargs.get("played_color")
        sacrifice = args[2] if len(args) > 2 else kwargs.get("sacrifice")
        top_move_eval = args[3] if len(args) > 3 else kwargs.get("top_move_eval") or kwargs.get("top_move_info")
        played_win_pct = kwargs.get("played_win_pct")
        played_cp = kwargs.get("played_cp")
        if len(after_board.move_stack) >= 1:
            before_board = after_board.copy()
            move = before_board.pop()
            if played_color is None:
                played_color = before_board.turn
        else:
            before_board = after_board.copy()
            move = None
            if played_color is None:
                played_color = not after_board.turn
    else:
        after_board = kwargs.get("after_board") or kwargs.get("board_after")
        before_board = kwargs.get("before_board") or kwargs.get("board_before")
        played_color = kwargs.get("played_color")
        sacrifice = kwargs.get("sacrifice")
        top_move_eval = kwargs.get("top_move_eval") or kwargs.get("top_move_info")
        played_win_pct = kwargs.get("played_win_pct")
        played_cp = kwargs.get("played_cp")
        move = kwargs.get("move") or kwargs.get("played_move")
        if played_color is None and before_board:
            played_color = before_board.turn
        elif played_color is None and after_board:
            played_color = not after_board.turn

    if not sacrifice or after_board is None:
        return False

    sac_type = sacrifice.get("type")

    # Check 1: Top move has forced checkmate
    if top_move_eval:
        mate = top_move_eval.get("mate")
        if mate is not None and mate > 0:
            return True

    # Check 2: Immediate opponent acceptance refutation (checkmate in 1-2 moves)
    sac_sq = sacrifice.get("square_index")
    if sac_sq is None and "square" in sacrifice:
        val_sq = sacrifice["square"]
        if isinstance(val_sq, int):
            sac_sq = val_sq
        elif isinstance(val_sq, str):
            try:
                sac_sq = chess.parse_square(val_sq)
            except Exception:
                sac_sq = None

    if sac_sq is not None:
        acceptance_moves = [
            m for m in after_board.legal_moves
            if m.to_square == sac_sq and after_board.is_capture(m)
        ]
        for acc_m in acceptance_moves:
            b_acc = after_board.copy()
            b_acc.push(acc_m)
            # Check for mate in 1
            is_mate = False
            for resp in b_acc.legal_moves:
                b_acc.push(resp)
                if b_acc.is_checkmate():
                    is_mate = True
                b_acc.pop()
                if is_mate:
                    return True
            # Check for mate in 2
            for resp in b_acc.legal_moves:
                b_acc.push(resp)
                if b_acc.is_check():
                    opp_replies = list(b_acc.legal_moves)
                    if opp_replies:
                        all_replies_mate = True
                        for r_opp in opp_replies:
                            b_acc.push(r_opp)
                            has_mate = False
                            for r_m2 in b_acc.legal_moves:
                                b_acc.push(r_m2)
                                if b_acc.is_checkmate():
                                    has_mate = True
                                b_acc.pop()
                                if has_mate:
                                    break
                            b_acc.pop()
                            if not has_mate:
                                all_replies_mate = False
                                break
                        if all_replies_mate:
                            return True
                b_acc.pop()

    # Check 3: PV Continuation regains material or wins opposing major piece within 3-5 plies
    # following opponent acceptance, OR if opponent declines acceptance in PV, player maintains decisive advantage
    if top_move_eval and top_move_eval.get("pv_uci") and before_board is not None and played_color is not None:
        pv_uci = top_move_eval["pv_uci"]
        if len(pv_uci) >= 2:
            def get_mat(b: chess.Board, col: chess.Color) -> int:
                return sum(PIECE_VALUES[p.piece_type] for p in b.piece_map().values() if p.color == col)

            opp_col = not played_color
            start_diff = get_mat(before_board, played_color) - get_mat(before_board, opp_col)
            opp_queens_start = len(before_board.pieces(chess.QUEEN, opp_col))
            opp_rooks_start = len(before_board.pieces(chess.ROOK, opp_col))

            temp_b = before_board.copy()
            # Did opponent accept the sacrifice on move 1 of PV?
            m_opp = chess.Move.from_uci(pv_uci[1]) if len(pv_uci) > 1 else None
            opp_accepted_in_pv = False
            if m_opp and sac_sq is not None:
                if m_opp.to_square == sac_sq:
                    opp_accepted_in_pv = True

            for idx, uci_str in enumerate(pv_uci[:6]):
                try:
                    m = chess.Move.from_uci(uci_str)
                    if m in temp_b.legal_moves:
                        temp_b.push(m)
                        if temp_b.is_checkmate() and temp_b.turn != played_color:
                            return True
                        if idx % 2 == 0 and idx >= 2:
                            now_diff = get_mat(temp_b, played_color) - get_mat(temp_b, opp_col)
                            if opp_accepted_in_pv:
                                if now_diff >= start_diff:
                                    return True
                                opp_queens_now = len(temp_b.pieces(chess.QUEEN, opp_col))
                                opp_rooks_now = len(temp_b.pieces(chess.ROOK, opp_col))
                                if opp_queens_now < opp_queens_start or opp_rooks_now < opp_rooks_start:
                                    return True
                    else:
                        break
                except Exception:
                    break

            # If opponent declines the sacrifice in PV, the sacrifice is justified only if player
            # maintains an overwhelming decisive advantage (>= +3.0 pawns / >= 80% win prob)
            if not opp_accepted_in_pv:
                top_cp = top_move_eval.get("cp", 0)
                top_win = top_move_eval.get("win_percent", 0.0)
                if top_cp is not None and top_cp >= 300 and top_win >= 80.0:
                    return True

    # Check 4: Clearance sacrifices parrying an immediate mate threat with decisive advantage
    if sac_type == "clearance_sacrifice":
        if played_cp is not None and played_cp >= 300 and (played_win_pct is not None and played_win_pct >= 80.0):
            return True
        if top_move_eval:
            top_cp = top_move_eval.get("cp", 0)
            top_win = top_move_eval.get("win_percent", 0.0)
            if top_cp is not None and top_cp >= 300 and top_win >= 80.0:
                return True

    return False

