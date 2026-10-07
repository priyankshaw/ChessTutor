"""Explain verified board changes, without inferring threats from attacker counts."""
import chess


def side(color):
    return "White" if color else "Black"


def piece_label(board, square):
    piece = board.piece_at(square)
    if not piece:
        return f"the square {chess.square_name(square)}"
    return f"{side(piece.color)}'s {chess.piece_name(piece.piece_type)} on {chess.square_name(square)}"


def joined(items):
    items = list(items)
    if len(items) < 2:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def attacks(board, square):
    piece = board.piece_at(square)
    if not piece:
        return set()
    # An absolutely pinned piece cannot leave its king's pin line.
    return set(board.attacks(square) & board.pin(piece.color, square))


def guards(board, color, square):
    return {origin for origin in board.attackers(color, square) if square in attacks(board, origin)}


def defense_changes(before, after, color):
    changes = []
    for square, piece in after.piece_map().items():
        if piece.color != color or piece.piece_type == chess.KING or before.piece_at(square) != piece:
            continue
        old = guards(before, color, square)
        new = guards(after, color, square)
        lost = old - new
        gained = new - old
        if after.move_stack:
            moved = after.peek()
            if moved.from_square in old and moved.to_square in new:
                # The same piece remains a guard after relocating.
                lost.discard(moved.from_square)
                gained.discard(moved.to_square)
        if lost or gained:
            enemy = guards(after, not color, square)
            priority = (bool(enemy), piece.piece_type == chess.QUEEN, bool(lost), chess.piece_name(piece.piece_type))
            changes.append({"square": square, "lost": lost, "gained": gained, "guards": new,
                            "attackers": enemy, "priority": priority})
    return sorted(changes, key=lambda change: change["priority"], reverse=True)


def exposed_line(board, blocker):
    """Find a single friendly blocker between an enemy slider and a valuable piece."""
    piece = board.piece_at(blocker)
    if not piece:
        return None
    without = board.copy(stack=False)
    without.remove_piece_at(blocker)
    targets = sorted(board.piece_map(), key=lambda sq: board.piece_at(sq).piece_type, reverse=True)
    for target in targets:
        protected = board.piece_at(target)
        if protected.color != piece.color or protected.piece_type not in (chess.KING, chess.QUEEN, chess.ROOK):
            continue
        for enemy in without.attackers(not piece.color, target):
            slider = board.piece_at(enemy)
            if slider.piece_type not in (chess.BISHOP, chess.ROOK, chess.QUEEN):
                continue
            if chess.between(enemy, target) & board.occupied == chess.BB_SQUARES[blocker]:
                return {"blocker": blocker, "attacker": enemy, "target": target}
    return None


def move_facts(before, move, include_controls=True):
    if move not in before.legal_moves:
        return []
    mover = before.piece_at(move.from_square)
    san = before.san(move)
    after = before.copy()
    after.push(move)
    origin = chess.square_name(move.from_square)
    destination = chess.square_name(move.to_square)
    name = chess.piece_name(mover.piece_type)
    if before.is_castling(move):
        rook_from = chess.square(7 if destination[0] == 'g' else 0, chess.square_rank(move.from_square))
        rook_to = chess.square(5 if destination[0] == 'g' else 3, chess.square_rank(move.from_square))
        opening = f"{san} moves {side(mover.color)}'s king from {origin} to {destination} and rook from {chess.square_name(rook_from)} to {chess.square_name(rook_to)}."
    else:
        opening = f"{san} moves {side(mover.color)}'s {name} from {origin} to {destination}."
    facts = [{"kind": "move", "text": opening, "squares": [origin, destination]}]
    if before.is_capture(move):
        captured_square = move.to_square
        if before.is_en_passant(move):
            captured_square += -8 if mover.color else 8
        facts.append({"kind": "capture", "text": f"It captures {piece_label(before, captured_square)}{' en passant' if before.is_en_passant(move) else ''}.",
                      "squares": [chess.square_name(captured_square)]})
    if move.promotion:
        facts.append({"kind": "promotion", "text": f"The pawn promotes to a {chess.piece_name(move.promotion)} on {destination}.", "squares": [destination]})
    if after.is_check():
        facts.append({"kind": "check", "text": f"It {'checkmates' if after.is_checkmate() else 'checks'} {piece_label(after, after.king(after.turn))}.",
                      "squares": [chess.square_name(after.king(after.turn))]})

    changes = defense_changes(before, after, mover.color)
    for change in changes[:2]:
        target = change['square']
        if change['lost'] and (change['attackers'] or not any(item['attackers'] and item['lost'] for item in changes)):
            lost = joined(piece_label(before, sq) for sq in sorted(change['lost']))
            text = f"{lost.capitalize()} no longer defends {piece_label(after, target)}."
            if change['attackers']:
                text += f" That piece is attacked by {joined([piece_label(after, sq) for sq in sorted(change['attackers'])])}."
            text += (f" Its remaining guard{'s are' if len(change['guards']) > 1 else ' is'} {joined([piece_label(after, sq) for sq in sorted(change['guards'])])}."
                     if change['guards'] else " It now has no piece defending it.")
            facts.append({"kind": "lost_defense", "text": text, "squares": [chess.square_name(target)]})
            for guard in sorted(change['guards']):
                line = exposed_line(after, guard)
                if line:
                    text = f"{piece_label(after, guard).capitalize()} also blocks {piece_label(after, line['attacker'])} from {piece_label(after, line['target'])}; moving this guard off that line exposes the {chess.piece_name(after.piece_at(line['target']).piece_type)}."
                    facts.append({"kind": "shield", "text": text, "squares": [chess.square_name(sq) for sq in (guard, line['attacker'], line['target'])]})
        if change['gained']:
            text = f"{joined([piece_label(after, sq) for sq in sorted(change['gained'])]).capitalize()} now defends {piece_label(after, target)}."
            facts.append({"kind": "new_defense", "text": text, "squares": [chess.square_name(target)]})

    # Include newly created attacks by *any* piece (including discovered attacks).
    new_attacks = []
    for target, piece in after.piece_map().items():
        if piece.color == mover.color or piece.piece_type == chess.KING:
            continue
        old = guards(before, mover.color, target) if before.piece_at(target) == piece else set()
        new = guards(after, mover.color, target)
        for origin_square in new - old:
            new_attacks.append((piece.piece_type, origin_square, target))
    for _, attacker, target in sorted(new_attacks, reverse=True)[:2]:
        facts.append({"kind": "attack", "text": f"{piece_label(after, attacker).capitalize()} attacks {piece_label(after, target)}.",
                      "squares": [chess.square_name(attacker), chess.square_name(target)]})
    if include_controls and len(facts) == 1:
        new = attacks(after, move.to_square) - attacks(before, move.from_square)
        empty = [sq for sq in new if after.piece_at(sq) is None]
        central = (chess.D4, chess.E4, chess.D5, chess.E5, chess.C4, chess.C5, chess.F4, chess.F5)
        empty.sort(key=lambda sq: (sq not in central, sq))
        if empty:
            names = [chess.square_name(sq) for sq in empty[:4]]
            facts.append({"kind": "control", "text": f"From {destination}, it newly controls {joined(names)}.", "squares": names})
    return facts


def short_piece(board, square):
    piece = board.piece_at(square)
    return f"{chess.piece_name(piece.piece_type)} on {chess.square_name(square)}" if piece else chess.square_name(square)


def major_fork_targets(board, square):
    """A knight's legal attacks on at least two enemy queens or rooks."""
    piece = board.piece_at(square)
    if not piece or piece.piece_type != chess.KNIGHT:
        return []
    targets = [target for target in attacks(board, square)
               if board.piece_at(target) and board.piece_at(target).color != piece.color
               and board.piece_at(target).piece_type in (chess.QUEEN, chess.ROOK)]
    return sorted(targets, key=lambda target: (-board.piece_at(target).piece_type, target)) if len(targets) >= 2 else []


def concise_effect(before, move, reply_info=None):
    """Pick one useful consequence, rather than narrating every changed attack."""
    after = before.copy()
    after.push(move)
    mover = before.piece_at(move.from_square)
    name = chess.piece_name(mover.piece_type)
    destination = chess.square_name(move.to_square)
    if after.is_checkmate():
        return "Delivers checkmate."
    if after.is_stalemate():
        return "Leaves no legal reply: stalemate."
    reply = None
    if reply_info:
        try:
            reply = chess.Move.from_uci(reply_info.get('move_uci', ''))
            if reply not in after.legal_moves:
                reply = None
        except ValueError:
            pass
    if reply and after.gives_check(reply):
        following = after.copy()
        following.push(reply)
        if following.is_checkmate():
            return f"Allows {after.san(reply)}: checkmate."
    for change in defense_changes(before, after, mover.color):
        if not change['lost'] or not change['attackers']:
            continue
        target = change['square']
        if reply and reply.to_square == target and after.is_capture(reply):
            guard = chess.piece_name(before.piece_at(next(iter(sorted(change['lost'])))).piece_type)
            return f"Removes the {guard}'s defence of {chess.square_name(target)}; {after.san(reply)} captures that {chess.piece_name(after.piece_at(target).piece_type)}."
    if move.promotion:
        action = (f"Captures the {short_piece(before, move.to_square)} and promotes" if before.is_capture(move)
                  else 'Promotes')
        return f"{action} to a {chess.piece_name(move.promotion)}{' on ' + destination if not before.is_capture(move) else ''}{', with check' if after.is_check() else ''}."
    if before.is_castling(move):
        rook_to = chess.square(5 if destination[0] == 'g' else 3, chess.square_rank(move.to_square))
        return f"Castles { 'kingside' if destination[0] == 'g' else 'queenside'} and brings the rook to {chess.square_name(rook_to)}."
    if before.is_capture(move):
        captured = move.to_square + (-8 if mover.color else 8) if before.is_en_passant(move) else move.to_square
        fork = major_fork_targets(after, move.to_square)
        if fork:
            return f"Takes the {short_piece(before, captured)} and forks the {short_piece(after, fork[0])} and {short_piece(after, fork[1])}{', with check' if after.is_check() else ''}."
        return f"Takes the {short_piece(before, captured)}{' en passant' if before.is_en_passant(move) else ''}{', with check' if after.is_check() else ''}."
    if after.is_check():
        targets = sorted((square for square, piece in after.piece_map().items()
                          if piece.color != mover.color and piece.piece_type in (chess.QUEEN, chess.ROOK)),
                         key=lambda square: -after.piece_at(square).piece_type)
        for target in targets:
            for origin in sorted(guards(after, mover.color, target)):
                slider = after.piece_at(origin)
                if slider.piece_type not in (chess.BISHOP, chess.ROOK, chess.QUEEN):
                    continue
                if before.piece_at(origin) == slider and target not in attacks(before, origin):
                    return f"Checks the king, letting your {short_piece(after, origin)} attack the {short_piece(after, target)}."
    if after.is_check() and reply and after.is_capture(reply) and reply.to_square == move.to_square:
        return f"Checks the king on {chess.square_name(after.king(after.turn))}."
    # A capture of the moved piece is worth mentioning, without assuming it loses material.
    if reply and after.is_capture(reply) and reply.to_square == move.to_square:
        return f"{after.san(reply)} can capture this {name} on {destination}."
    targets = [sq for sq in attacks(after, move.to_square)
               if after.piece_at(sq) and after.piece_at(sq).color != mover.color
               and after.piece_at(sq).piece_type != chess.KING]
    targets.sort(key=lambda sq: (-after.piece_at(sq).piece_type, sq))
    home_rank = 0 if mover.color else 7
    developing = mover.piece_type in (chess.KNIGHT, chess.BISHOP) and chess.square_rank(move.from_square) == home_rank
    if targets:
        target = targets[0]
        if developing and after.piece_at(target).piece_type == chess.PAWN:
            return f"Develops the {name} and pressures {chess.square_name(target)}{', with check' if after.is_check() else ''}."
        if len(targets) > 1 and all(after.piece_at(sq).piece_type >= chess.ROOK for sq in targets[:2]):
            return f"Attacks the {short_piece(after, targets[0])} and {short_piece(after, targets[1])}."
        return f"Attacks the {short_piece(after, target)}{', with check' if after.is_check() else ''}."
    if after.is_check():
        return f"Checks the king on {chess.square_name(after.king(after.turn))}."
    for change in defense_changes(before, after, mover.color):
        if change['gained'] and change['attackers']:
            return f"Adds a defender to the attacked {short_piece(after, change['square'])}."
    central = [sq for sq in (chess.D4, chess.E4, chess.D5, chess.E5)
               if sq in attacks(after, move.to_square) - attacks(before, move.from_square)]
    if developing:
        if mover.piece_type == chess.BISHOP and chess.square_file(move.from_square) == 5 and before.has_kingside_castling_rights(mover.color):
            return f"Develops the bishop, clearing {chess.square_name(move.from_square)} for castling."
        return f"Develops the {name}" + (f" to control {joined(chess.square_name(sq) for sq in central[:2])}." if central else f" to {destination}.")
    if mover.piece_type == chess.PAWN and move.to_square in (chess.D4, chess.E4, chess.D5, chess.E5):
        return f"Claims central space on {destination}."
    if mover.piece_type == chess.PAWN:
        controls = sorted(attacks(after, move.to_square) - attacks(before, move.from_square))
        if controls:
            return f"Controls {joined(chess.square_name(sq) for sq in controls[:2])}."
    if mover.piece_type == chess.ROOK:
        file_mask = chess.BB_FILES[chess.square_file(move.to_square)]
        if not (after.pieces_mask(chess.PAWN, mover.color) & file_mask):
            openness = 'half-open' if after.pieces_mask(chess.PAWN, not mover.color) & file_mask else 'open'
            return f"Places the rook on the {openness} {destination[0]}-file."
    return f"Repositions the {name} to {destination}" + (f", controlling {joined(chess.square_name(sq) for sq in central[:2])}." if central else ".")


def explain_line(board, move_info, limit=4):
    """Replay the actual legal PV, giving each move's concrete consequence."""
    if not move_info:
        return []
    line = move_info.get('pv_uci') or move_info.get('pv_san') or []
    use_uci = bool(move_info.get('pv_uci'))
    current = board.copy()
    steps = []
    for notation in line[:limit]:
        try:
            move = chess.Move.from_uci(notation) if use_uci else current.parse_san(notation)
            if move not in current.legal_moves:
                break
            label = f"{current.fullmove_number}{'.' if current.turn else '...'}{current.san(move)}"
            text = concise_effect(current, move)
            steps.append({"move": label, "san": current.san(move), "text": text, "uci": move.uci()})
            current.push(move)
        except (ValueError, TypeError):
            break
    return steps


def concrete_explanation(before, move, best_info, reply_info):
    after = before.copy()
    after.push(move)
    played = move_facts(before, move)
    best = []
    best_move = None
    if best_info:
        try:
            best_move = chess.Move.from_uci(best_info.get('move_uci', ''))
            if best_move not in before.legal_moves:
                best_move = None
        except ValueError:
            pass
    if best_move:
        best = move_facts(before, best_move)
        best_after = before.copy()
        best_after.push(best_move)
        if move != best_move:
            for change in defense_changes(before, after, before.turn)[:2]:
                if best_after.piece_at(change['square']) != after.piece_at(change['square']):
                    continue
                retained = change['lost'] & guards(best_after, before.turn, change['square'])
                if retained:
                    text = f"Unlike {before.san(move)}, {before.san(best_move)} keeps {joined([piece_label(best_after, sq) for sq in sorted(retained)])} defending {piece_label(best_after, change['square'])}."
                    best.append({"kind": "comparison", "text": text, "squares": [chess.square_name(change['square'])]})
    played_steps = explain_line(after, reply_info)
    best_steps = explain_line(before, best_info)
    why_played = concise_effect(before, move, reply_info)
    why_best = concise_effect(before, best_move) if best_move else 'No engine recommendation available.'
    if best_move and move != best_move:
        # Prioritise the difference that avoids the played move's problem.
        for change in defense_changes(before, after, before.turn):
            if not change['attackers'] or not change['lost'] or best_after.piece_at(change['square']) != after.piece_at(change['square']):
                continue
            retained = change['lost'] & guards(best_after, before.turn, change['square'])
            if retained:
                guard = chess.piece_name(best_after.piece_at(min(retained)).piece_type)
                why_best = f"Keeps the {guard} defending {chess.square_name(change['square'])}"
                queen_defense = next((fact for fact in best if fact['kind'] == 'new_defense' and best_after.piece_at(chess.parse_square(fact['squares'][0])).piece_type == chess.QUEEN), None)
                why_best += f" and backs the queen on {queen_defense['squares'][0]}." if queen_defense else "."
                break
    impact = why_played
    return {"why_played": why_played, "why_best": why_best, "what_it_prevents_or_creates": impact,
            "played_facts": played, "best_facts": best, "best_steps": best_steps, "refutation_steps": played_steps}
