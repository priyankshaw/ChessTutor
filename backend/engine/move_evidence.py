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
            facts = move_facts(current, move)
            # Keep a variation readable: motion plus its most direct effect.
            preferred = next((fact for fact in facts[1:] if fact['kind'] in ('capture', 'check', 'promotion', 'attack')), None)
            if preferred is None and len(facts) > 1:
                preferred = facts[1]
            text = facts[0]['text'] + (f" {preferred['text']}" if preferred else '')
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
    why_played = ' '.join(fact['text'] for fact in played)
    if played_steps:
        why_played += f" The engine's reply is {played_steps[0]['move']}: {played_steps[0]['text']}"
    why_best = ' '.join(fact['text'] for fact in best) if best else 'No legal engine recommendation is available for this position.'
    if best_move and move != best_move:
        why_best += " This is the engine's preferred continuation, not a guarantee that every reply is forced."
    impact = next((fact['text'] for fact in played if fact['kind'] in ('lost_defense', 'attack', 'capture', 'check')), played[0]['text'])
    return {"why_played": why_played, "why_best": why_best, "what_it_prevents_or_creates": impact,
            "played_facts": played, "best_facts": best, "best_steps": best_steps, "refutation_steps": played_steps}
