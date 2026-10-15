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
    """A piece's legal attacks on at least two enemy queens or rooks."""
    piece = board.piece_at(square)
    if not piece:
        return []
    targets = [target for target in attacks(board, square)
               if board.piece_at(target) and board.piece_at(target).color != piece.color
               and board.piece_at(target).piece_type in (chess.QUEEN, chess.ROOK)]
    return sorted(targets, key=lambda target: (-board.piece_at(target).piece_type, target)) if len(targets) >= 2 else []


def immediate_recapture(before, move, reply_info):
    after = before.copy()
    after.push(move)
    try:
        reply = chess.Move.from_uci((reply_info or {}).get('move_uci', ''))
    except (ValueError, TypeError):
        return None
    if reply in after.legal_moves and reply.to_square == move.to_square and after.is_capture(reply):
        return reply
    return None


def promotion_purpose(before, move):
    """Explain a legal promotion defence or progress of a passed pawn."""
    mover = before.piece_at(move.from_square)
    after = before.copy()
    after.push(move)
    direction = 8 if mover.color else -8
    opponent = not mover.color
    for pawn in sorted(after.pieces(chess.PAWN, opponent)):
        if chess.square_rank(pawn) != (6 if opponent else 1):
            continue
        landing = pawn + (8 if opponent else -8)
        if landing == move.to_square and mover.piece_type != chess.PAWN:
            return f"Blocks the pawn on {chess.square_name(pawn)} from promoting on {chess.square_name(landing)}."
        promote = chess.Move(pawn, landing, promotion=chess.QUEEN)
        if promote not in after.legal_moves or landing not in attacks(after, move.to_square):
            continue
        if landing in attacks(before, move.from_square):
            continue
        promoted = after.copy()
        promoted.push(promote)
        capture = chess.Move(move.to_square, landing)
        if capture in promoted.legal_moves and promoted.is_capture(capture):
            return f"Guards {chess.square_name(landing)} against promotion; {after.san(promote)} can be answered with {promoted.san(capture)}."
    if mover.piece_type != chess.PAWN or before.is_capture(move):
        return None
    # A friendly pawn in front blocks this pawn's own route to promotion.
    ahead = [square for square in chess.SQUARES
             if chess.square_file(square) == chess.square_file(move.to_square)
             and (square - move.to_square) * direction > 0]
    if any(after.piece_at(square) == chess.Piece(chess.PAWN, mover.color) for square in ahead):
        return None
    rivals = [square for square in after.pieces(chess.PAWN, opponent)
              if abs(chess.square_file(square) - chess.square_file(move.to_square)) <= 1
              and (chess.square_rank(square) - chess.square_rank(move.to_square)) * direction > 0]
    advanced_ranks = (3, 4, 5, 6) if mover.color else (1, 2, 3, 4)
    if rivals or chess.square_rank(move.to_square) not in advanced_ranks:
        return None
    promotion_square = chess.square(chess.square_file(move.to_square), 7 if mover.color else 0)
    return f"Advances the passed {chess.square_name(move.to_square)[0]}-pawn toward promotion on {chess.square_name(promotion_square)}."


def moved_pawn_defense(before, move, after):
    """A pawn relocation can put an attacked pawn under an existing guard."""
    pawn = before.piece_at(move.from_square)
    if pawn.piece_type != chess.PAWN or before.is_capture(move) or guards(before, pawn.color, move.from_square):
        return None
    old_attackers = guards(before, not pawn.color, move.from_square)
    defenders = guards(after, pawn.color, move.to_square)
    for origin in sorted(old_attackers):
        capture = chess.Move(origin, move.to_square)
        if capture not in after.legal_moves or not after.is_capture(capture):
            continue
        captured = after.copy()
        captured.push(capture)
        for defender in sorted(defenders):
            recapture = chess.Move(defender, move.to_square)
            if recapture in captured.legal_moves and captured.is_capture(recapture):
                return f"Protects your pawn on {chess.square_name(move.to_square)} from the {short_piece(after, origin)} with the {short_piece(after, defender)}."
    return None


def escape_attack(before, move, after):
    """Name an existing attack that a quiet piece relocation actually escapes."""
    piece = before.piece_at(move.from_square)
    if piece.piece_type == chess.KING or before.is_capture(move):
        return None
    enemy_turn = before.copy()
    enemy_turn.turn = not piece.color
    captures = [capture for capture in enemy_turn.legal_moves
                if capture.to_square == move.from_square and enemy_turn.is_capture(capture)]
    if not captures or any(capture.to_square == move.to_square and after.is_capture(capture) for capture in after.legal_moves):
        return None
    attacker = min(captures, key=lambda capture: before.piece_at(capture.from_square).piece_type).from_square
    if piece.piece_type == chess.PAWN and before.piece_at(attacker).piece_type == chess.PAWN:
        return None
    return f"Moves your {chess.piece_name(piece.piece_type)} away from the attacking {short_piece(before, attacker)}."


def king_flight(before, move):
    """Prove that a pawn move supplies a new legal king escape against check."""
    pawn = before.piece_at(move.from_square)
    king = before.king(before.turn)
    if (pawn.piece_type != chess.PAWN or before.is_capture(move) or before.is_check()
            or chess.square_file(king) not in (1, 2, 6, 7)
            or chess.square_distance(king, move.from_square) != 1):
        return None
    after = before.copy()
    after.push(move)
    escape = chess.Move(king, move.from_square)
    original = before.copy()
    original.turn = after.turn
    for check in sorted(after.legal_moves, key=lambda candidate: candidate.uci()):
        if not after.gives_check(check) or check not in original.legal_moves or not original.gives_check(check):
            continue
        checked = after.copy()
        checked.push(check)
        old_checked = original.copy()
        old_checked.push(check)
        if escape in checked.legal_moves and escape not in old_checked.legal_moves:
            return {'text': f"Creates {chess.square_name(move.from_square)} as an escape square for your king against {after.san(check)}.",
                    'line': [before.san(move), after.san(check), checked.san(escape)], 'label': 'Test the king escape'}
    return None


def pawn_exchange_structure(before, move, reply_info):
    """Name a pawn weakness created by a verified, fair minor-piece exchange."""
    mover = before.piece_at(move.from_square)
    victim = before.piece_at(move.to_square)
    if not victim or {mover.piece_type, victim.piece_type} != {chess.BISHOP, chess.KNIGHT}:
        return None
    after = before.copy()
    after.push(move)
    reply = immediate_recapture(before, move, reply_info)
    if not reply:
        return None
    pawn = after.piece_at(reply.from_square)
    if pawn.piece_type != chess.PAWN:
        return None
    after.push(reply)
    pawns = sorted(after.pieces(chess.PAWN, pawn.color) & chess.SquareSet(chess.BB_FILES[chess.square_file(reply.to_square)]))
    if len(pawns) < 2:
        return None
    # Name the recapturing pawn and its nearest same-file neighbour even if the
    # position already contained several pawns on this file.
    neighbour = min((square for square in pawns if square != reply.to_square), key=lambda square: abs(square - reply.to_square))
    pawns = sorted([reply.to_square, neighbour])
    side = 'White' if pawn.color else 'Black'
    squares = joined(chess.square_name(square) for square in pawns)
    return (f"Trades a {chess.piece_name(mover.piece_type)} for a {chess.piece_name(victim.piece_type)}"
            f"{' with check' if before.gives_check(move) else ''}; "
            f"{side}'s doubled pawns on {squares} cannot defend each other.")


def useful_defense(before, after, move):
    """An attacked pawn matters more than a harmless attack on a defended pawn."""
    mover = before.piece_at(move.from_square)
    targets = [sq for sq in attacks(after, move.to_square)
               if after.piece_at(sq) and after.piece_at(sq).color != mover.color
               and after.piece_at(sq).piece_type != chess.KING]
    if any(after.piece_at(sq).piece_type != chess.PAWN or not guards(after, not mover.color, sq) for sq in targets):
        return None
    candidates = []
    for change in defense_changes(before, after, mover.color):
        if not change['gained'] or not change['attackers']:
            continue
        captures = [chess.Move(origin, change['square']) for origin in change['attackers']]
        captures = [capture for capture in captures if capture in after.legal_moves and after.is_capture(capture)]
        if captures:
            attacker = min(captures, key=lambda capture: after.piece_at(capture.from_square).piece_type).from_square
            candidates.append((change['square'] not in attacks(after, move.to_square),
                               len(guards(before, mover.color, change['square'])), change['square'], attacker))
    if not candidates:
        return None
    _, _, target, attacker = min(candidates)
    return f"Adds a defender to your {short_piece(after, target)} against the opponent's {short_piece(after, attacker)}."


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
        structure = pawn_exchange_structure(before, move, reply_info)
        if structure:
            return structure
        recapture = immediate_recapture(before, move, reply_info)
        if recapture and mover.piece_type == before.piece_at(captured).piece_type == chess.QUEEN:
            return f"Exchanges queens on {destination} if {side(not mover.color)} replies {after.san(recapture)}."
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
        recaptured = after.copy()
        recaptured.push(reply)
        recaptures = [candidate for candidate in recaptured.legal_moves
                      if candidate.to_square == move.to_square and recaptured.is_capture(candidate)]
        if mover.piece_type == after.piece_at(reply.from_square).piece_type and recaptures:
            return f"Offers a {name} exchange on {destination}; {after.san(reply)} can be answered with {recaptured.san(recaptures[0])}."
        return f"{after.san(reply)} can capture this {name} on {destination}."
    forcing_pawn_attack = mover.piece_type == chess.PAWN and any(
        after.piece_at(square) and after.piece_at(square).color != mover.color
        and chess.KNIGHT <= after.piece_at(square).piece_type <= chess.QUEEN
        for square in attacks(after, move.to_square))
    promotion = promotion_purpose(before, move) if not after.is_check() and not forcing_pawn_attack else None
    if promotion:
        return promotion
    flight = king_flight(before, move) if not after.is_check() else None
    if flight:
        return flight['text']
    pawn_defense = moved_pawn_defense(before, move, after) if not after.is_check() else None
    if pawn_defense:
        return pawn_defense
    if mover.piece_type == chess.PAWN and after.is_pinned(mover.color, move.to_square):
        pin = exposed_line(after, move.to_square)
        if pin and pin['target'] == after.king(mover.color):
            targets = [square for square in after.attacks(move.to_square)
                       if after.piece_at(square) and after.piece_at(square).color != mover.color]
            if targets:
                target = max(targets, key=lambda square: after.piece_at(square).piece_type)
                return f"Cannot capture the {short_piece(after, target)} yet: moving the {destination[0]}-pawn would expose your king to the {short_piece(after, pin['attacker'])}."
            return f"Advances the {destination[0]}-pawn while blocking the {short_piece(after, pin['attacker'])} from checking your king."
    defense = useful_defense(before, after, move) if not after.is_check() else None
    if defense:
        return defense
    targets = [sq for sq in attacks(after, move.to_square)
               if after.piece_at(sq) and after.piece_at(sq).color != mover.color
               and after.piece_at(sq).piece_type != chess.KING]
    targets.sort(key=lambda sq: (-after.piece_at(sq).piece_type, sq))
    if not after.is_check() and mover.piece_type in (chess.BISHOP, chess.ROOK, chess.QUEEN):
        for target in targets:
            pin = exposed_line(after, target)
            if pin and pin['attacker'] == move.to_square:
                protected = after.piece_at(pin['target'])
                return (f"Pins the {short_piece(after, target)} to the {short_piece(after, pin['target'])}; "
                        f"leaving that line would expose the {chess.piece_name(protected.piece_type)}.")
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
    escape = escape_attack(before, move, after)
    if escape:
        return escape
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
