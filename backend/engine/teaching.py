"""Turn position differences and legal engine lines into short coaching comparisons.

These are evidence detectors, not opening-name or move-number templates. A plan is
described as possible; material wins and forced replies are not inferred from attacks.
"""
import chess

from .move_evidence import attacks, concise_effect, guards, joined, king_flight, major_fork_targets, pawn_exchange_structure, short_piece

PROBLEM_MOVES = {'inaccuracy', 'mistake', 'miss', 'blunder'}


def legal_line(board, info, limit=6):
    current = board.copy()
    steps = []
    notation = (info or {}).get('pv_uci') or (info or {}).get('pv_san') or []
    use_uci = bool((info or {}).get('pv_uci'))
    for item in notation[:limit]:
        try:
            move = chess.Move.from_uci(item) if use_uci else current.parse_san(item)
            if move not in current.legal_moves:
                break
            steps.append({'move': move, 'san': current.san(move), 'before': current.copy()})
            current.push(move)
        except (ValueError, TypeError):
            break
    return steps


def future_pawn_challengers(board, color, target):
    """Existing adjacent-file pawns that can still advance to attack this square.

    Temporary piece blockers do not erase a pawn's future ability to challenge a
    square. This is a structural possibility, not a promised or immediately legal advance.
"""
    rank = chess.square_rank(target) - (1 if color else -1)
    if not 0 <= rank <= 7:
        return []
    direction = 1 if color else -1
    candidates = []
    for origin in sorted(board.pieces(chess.PAWN, color)):
        file = chess.square_file(origin)
        if abs(file - chess.square_file(target)) != 1:
            continue
        distance = (rank - chess.square_rank(origin)) * direction
        if distance < 0:
            continue
        candidates.append({'origin': origin, 'square': chess.square(file, rank), 'distance': distance})
    return candidates


def knight_route(board, color, target):
    """A reachable square in at most two knight moves, with a legal first move."""
    current = board.copy()
    current.turn = color
    for first in current.legal_moves:
        piece = current.piece_at(first.from_square)
        if not piece or piece.piece_type != chess.KNIGHT:
            continue
        if guards(current, not color, first.to_square) & set(current.pieces(chess.PAWN, not color)):
            continue
        first_san = current.san(first)
        if first.to_square == target:
            return [first_san]
        following = current.copy()
        following.push(first)
        following.turn = color
        second = chess.Move(first.to_square, target)
        if second in following.legal_moves:
            return [first_san, following.san(second)]
    return []


def pawn_hole_comparison(before, after, move, best_after, best_move):
    if before.piece_at(move.from_square).piece_type != chess.PAWN or before.is_capture(move):
        return None
    color = before.turn
    candidates = []
    for target in chess.SQUARES:
        rank = chess.square_rank(target)
        if rank not in (3, 4) or after.piece_at(target):
            continue
        old = future_pawn_challengers(before, color, target)
        if not any(item['origin'] == move.from_square for item in old):
            continue
        if future_pawn_challengers(after, color, target):
            continue
        retained = future_pawn_challengers(best_after, color, target)
        if not retained:
            continue
        route = knight_route(after, not color, target)
        if not route:
            continue
        candidates.append((len(route), target, old, retained, route))
    if not candidates:
        return None
    _, target, old, retained, route = sorted(candidates, key=lambda item: (item[0], item[1]))[0]
    square = chess.square_name(target)
    advance = next(item for item in old if item['origin'] == move.from_square)
    challenge = chess.square_name(advance['square'])
    best_san = before.san(best_move)
    played = f"Gives Black a knight foothold on {square}" if color else f"Gives White a knight foothold on {square}"
    played += f"; your {chess.square_name(move.from_square)[0]}-pawn can no longer challenge it from {challenge}."
    if guards(best_after, color, target) & set(best_after.pieces(chess.PAWN, color)):
        best = f"{best_san} keeps {square} under pawn control, so a knight there can be challenged."
    else:
        strengthened = [sq for sq in best_after.pieces(chess.PAWN, color)
                        if guards(best_after, not color, sq)
                        and guards(best_after, color, sq) - guards(before, color, sq)]
        strengthened.sort(key=lambda sq: (sq not in (chess.D4, chess.E4, chess.D5, chess.E5), sq))
        effect = f"reinforces {chess.square_name(strengthened[0])}" if strengthened else concise_effect(before, best_move).rstrip('.')
        # Keep the sentence's chess notation intact rather than lowercasing it.
        effect = effect[0].lower() + effect[1:]
        best = f"{best_san} {effect} and keeps {challenge} available to challenge {square}."
    return {'played': played, 'best': best, 'theme': 'Pawn weaknesses',
            'lesson': 'Before advancing a pawn, check which enemy knight squares you stop challenging.',
            'evidence': [f"Black can aim for {'–'.join(route)}." if color else f"White can aim for {'–'.join(route)}.",
                         f"After {before.san(move)}, neither adjacent-file pawn can advance to attack {square} in this structure."],
            'squares': [square, challenge], 'plan': route}


def available_castling(board, color):
    current = board.copy()
    current.turn = color
    return [current.san(move) for move in current.generate_castling_moves()]


def queen_pawn_trade(before, move):
    """Prove that a pawn capture hitting the queen permits a safe countercapture.

    This conditional illustration need not be Stockfish's principal variation.
    Only a newly opened queen capture, recovering the pawn and attacking a major
    piece, earns space in the main explanation.
    """
    color = before.turn
    if before.piece_at(move.from_square).piece_type != chess.QUEEN or before.is_capture(move):
        return None
    after = before.copy()
    after.push(move)
    for reply in sorted(after.legal_moves, key=lambda candidate: candidate.uci()):
        if not after.is_capture(reply) or after.piece_at(reply.to_square) != chess.Piece(chess.PAWN, color):
            continue
        trial = after.copy()
        trial.push(reply)
        hits_queen = move.to_square in attacks(trial, reply.to_square)
        for capture in sorted(trial.legal_moves, key=lambda candidate: candidate.uci()):
            if capture.from_square != move.to_square or not trial.is_capture(capture):
                continue
            if trial.piece_at(capture.to_square) != chess.Piece(chess.PAWN, not color):
                continue
            original = after.copy()
            original.turn = color
            if capture in original.legal_moves:
                continue
            recovered = trial.copy()
            recovered.push(capture)
            if any(answer.to_square == capture.to_square and recovered.is_capture(answer) for answer in recovered.legal_moves):
                continue
            targets = [square for square in attacks(recovered, capture.to_square)
                       if recovered.piece_at(square) and recovered.piece_at(square).color != color
                       and recovered.piece_at(square).piece_type in (chess.QUEEN, chess.ROOK)]
            if not targets:
                continue
            target = max(targets, key=lambda square: recovered.piece_at(square).piece_type)
            reply_san, capture_san = after.san(reply), trial.san(capture)
            attacker = chess.piece_name(after.piece_at(reply.from_square).piece_type)
            tempo = ' and hits the queen' if hits_queen else ''
            return {'text': f"If the {attacker} takes {chess.square_name(reply.to_square)}{tempo}, {capture_san} recovers a pawn and attacks the {short_piece(recovered, target)}.",
                    'line': [before.san(move), reply_san, capture_san],
                    'label': 'Test the pawn trade'}
    return None


def exchange_continuation(before, line):
    """Explain a queen trade's payoff, rather than stop at its first recapture."""
    if len(line) < 3:
        return None
    first, reply, recovery = line[:3]
    mover = before.piece_at(first['move'].from_square)
    if mover.piece_type != chess.QUEEN or not before.is_capture(first['move']):
        return None
    if not reply['before'].is_capture(reply['move']) or reply['move'].to_square != first['move'].to_square:
        return None
    if not recovery['before'].is_capture(recovery['move']):
        return None
    victim = before.piece_at(first['move'].to_square)
    recovered_victim = recovery['before'].piece_at(recovery['move'].to_square)
    if not victim or not recovered_victim or chess.QUEEN not in (victim.piece_type, recovered_victim.piece_type):
        return None
    payoff = victim if victim.piece_type != chess.QUEEN else recovered_victim
    payoff_square = first['move'].to_square if victim.piece_type != chess.QUEEN else recovery['move'].to_square
    if payoff.piece_type == chess.QUEEN:
        return None
    recovered = recovery['before'].copy()
    recovered.push(recovery['move'])
    if any(answer.to_square == recovery['move'].to_square and recovered.is_capture(answer) for answer in recovered.legal_moves):
        return None
    notation = ' '.join(step['san'] for step in line[:3])
    text = f"In the engine line, {notation} trades queens and wins the {chess.piece_name(payoff.piece_type)} on {chess.square_name(payoff_square)}."
    targets = [square for square in attacks(recovered, recovery['move'].to_square)
               if recovered.piece_at(square) == chess.Piece(chess.ROOK, not mover.color)]
    if targets:
        text = text.rstrip('.') + f"; {recovery['san']} also attacks the rook on {chess.square_name(targets[0])}."
    return {'text': text, 'line': [step['san'] for step in line[:3]], 'label': 'Test the exchange'}


def queen_capture_trade(before, move):
    """Explain a queen capture whose recapture permits a queen countercapture."""
    if before.piece_at(move.from_square).piece_type != chess.QUEEN or not before.is_capture(move):
        return None
    after = before.copy()
    after.push(move)
    for reply in sorted(after.legal_moves, key=lambda candidate: candidate.uci()):
        if not after.is_capture(reply) or reply.to_square != move.to_square:
            continue
        trial = after.copy()
        trial.push(reply)
        for recovery in sorted(trial.legal_moves, key=lambda candidate: candidate.uci()):
            if trial.piece_at(recovery.to_square) != chess.Piece(chess.QUEEN, not before.turn):
                continue
            info = {'pv_san': [before.san(move), after.san(reply), trial.san(recovery)]}
            trade = exchange_continuation(before, legal_line(before, info))
            if trade:
                trade['text'] = trade['text'].replace('In the engine line,', 'A possible line,', 1)
                return trade
    return None


def best_purpose(before, move, best_line):
    """Explain the useful destination or continuation of the engine move."""
    color = before.turn
    piece = before.piece_at(move.from_square)
    after = before.copy()
    after.push(move)
    san = before.san(move)
    exchange = exchange_continuation(before, best_line)
    if exchange:
        return exchange['text']
    capture_trade = queen_capture_trade(before, move)
    if capture_trade:
        return capture_trade['text']
    trade = queen_pawn_trade(before, move)
    if trade:
        return trade['text']
    if before.is_castling(move):
        rank = chess.square_rank(move.to_square)
        king_file = chess.square_file(move.to_square)
        shield = [chess.square(file, rank + (1 if color else -1))
                  for file in range(max(0, king_file - 1), min(8, king_file + 2))]
        shield = [sq for sq in shield if after.piece_at(sq) == chess.Piece(chess.PAWN, color)]
        if shield:
            return f"Castles to shelter your king on {chess.square_name(move.to_square)} behind its pawns."
        return 'Castles away from the centre, but your king still lacks pawn cover.'
    if piece.piece_type in (chess.KNIGHT, chess.BISHOP) and chess.square_rank(move.from_square) == (0 if color else 7):
        new_castling = set(available_castling(after, color)) - set(available_castling(before, color))
        if new_castling:
            return f"{san} develops the {chess.piece_name(piece.piece_type)} and clears {chess.square_name(move.from_square)}, making {sorted(new_castling)[0]} available."
    if before.is_capture(move) and len(best_line) > 1:
        reply = best_line[1]
        if reply['before'].is_capture(reply['move']) and reply['move'].to_square == move.to_square:
            structure = pawn_exchange_structure(before, move, {'move_uci': reply['move'].uci()})
            if structure:
                return structure
            victim = before.piece_at(move.to_square)
            if victim and victim.piece_type == piece.piece_type:
                return f"Exchanges {chess.piece_name(piece.piece_type)}s on {chess.square_name(move.to_square)} if {reply['san']} recaptures."
            captured = move.to_square + (-8 if color else 8) if before.is_en_passant(move) else move.to_square
            return f"{san} takes the {short_piece(before, captured)} before {reply['san']} recaptures."
    return concise_effect(before, move)


def attack_comparison(before, after, played_move, best_after, best_move, replies, best_line):
    """Verify a chased piece, an attack resolved by capture, or a prevented pawn break."""
    color = before.turn
    played_san = before.san(played_move)
    best_san = before.san(best_move)
    if replies:
        first = replies[0]
        reply_after = after.copy()
        reply_after.push(first['move'])
        attacker = reply_after.piece_at(first['move'].to_square)
        threatened = sorted((sq for sq in attacks(reply_after, first['move'].to_square)
                             if reply_after.piece_at(sq) and reply_after.piece_at(sq).color == color
                             and reply_after.piece_at(sq).piece_type in (chess.QUEEN, chess.ROOK)),
                            key=lambda sq: -reply_after.piece_at(sq).piece_type)
        if attacker and attacker.piece_type in (chess.PAWN, chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN) and threatened and not after.is_capture(first['move']):
            target = threatened[0]
            # A comparison is established only if this exact reply no longer attacks
            # the same valuable piece after the engine move.
            avoided = first['move'] not in best_after.legal_moves
            if not avoided:
                probe = best_after.copy()
                probe.push(first['move'])
                origin = played_move.from_square if target == played_move.to_square else target
                target_after = best_move.to_square if best_move.from_square == origin else origin
                avoided = target_after not in attacks(probe, first['move'].to_square)
            if avoided:
                return {'theme': 'Move with tempo',
                        'played': f"Gives the opponent {first['san']}, attacking your {short_piece(reply_after, target)} with tempo.",
                        'best': f"{best_san} avoids that attack. {best_purpose(before, best_move, best_line)}",
                        'lesson': 'Choose a square that does your job without giving the opponent a free attack on your queen or rook.',
                        'evidence': [f"The attack occurs in the legal engine continuation after {played_san}."],
                        'squares': [chess.square_name(target), chess.square_name(first['move'].to_square)]}
            # Sometimes the engine answers a threat with a concrete countercapture.
            # Prove that reply, rather than asserting the threatened rook is saved.
            for enemy_target in attacks(probe, best_move.to_square):
                enemy_piece = probe.piece_at(enemy_target)
                if not enemy_piece or enemy_piece.color == color or enemy_piece.piece_type not in (chess.ROOK, chess.QUEEN):
                    continue
                counter = chess.Move(best_move.to_square, enemy_target)
                if counter not in probe.legal_moves or guards(probe, not color, enemy_target):
                    continue
                counter_san = probe.san(counter)
                return {'theme': 'Meet a threat with a threat',
                        'played': f"Allows {first['san']} to attack your {short_piece(reply_after, target)} without creating a countercapture.",
                        'best': f"{best_san} makes {first['san']} meet {counter_san}, taking the {short_piece(probe, enemy_target)}.",
                        'lesson': 'When defending is difficult, look for a concrete counterattack.',
                        'evidence': [f"{best_san} {first['san']} {counter_san} is legal; the countercapture is available, not forced."],
                        'squares': [chess.square_name(target), chess.square_name(enemy_target)],
                        'comparison_line': [best_san, first['san'], counter_san]}
        if attacker and attacker.piece_type == chess.PAWN and not after.is_capture(first['move']):
            targets = [sq for sq in attacks(reply_after, first['move'].to_square)
                       if reply_after.piece_at(sq) == chess.Piece(chess.PAWN, color)]
            if targets and targets[0] == played_move.to_square and before.piece_at(played_move.from_square).piece_type == chess.PAWN:
                target = targets[0]
                return {'theme': 'Pawn timing',
                        'played': f"Advances the pawn to {chess.square_name(target)}, where {first['san']} can challenge it immediately.",
                        'best': f"Keeps the pawn flexible on {chess.square_name(played_move.from_square)}. {best_purpose(before, best_move, best_line)}",
                        'lesson': 'Before fixing your pawn structure, check the opponent’s pawn break.',
                        'evidence': [f"After {first['san']}, the opponent's pawn attacks {chess.square_name(target)}."], 'squares': [chess.square_name(target)]}
            if targets and first['move'] not in best_after.legal_moves:
                return {'theme': 'Central pawn break',
                        'played': f"Allows {first['san']} to attack your pawn on {chess.square_name(targets[0])}.",
                        'best': f"{best_san} makes that pawn break unavailable. {best_purpose(before, best_move, best_line)}",
                        'lesson': 'Compare which side gets its useful pawn break first.',
                        'evidence': [f"{first['san']} is legal after {played_san}, but not after {best_san}."],
                        'squares': [chess.square_name(targets[0])]}
    if before.is_capture(best_move) and not after.is_check():
        captured_square = best_move.to_square + (-8 if color else 8) if before.is_en_passant(best_move) else best_move.to_square
        captured = before.piece_at(captured_square)
        if captured and after.piece_at(captured_square) == captured and best_move.from_square in attacks(before, captured_square) and after.piece_at(best_move.from_square) == before.piece_at(best_move.from_square):
            targets = [sq for sq in attacks(best_after, best_move.to_square)
                       if best_after.piece_at(sq) and best_after.piece_at(sq).color != color
                       and best_after.piece_at(sq).piece_type not in (chess.KING, chess.PAWN)]
            targets.sort(key=lambda sq: -best_after.piece_at(sq).piece_type)
            best = f"{best_san} removes that attacker" + (f" and attacks the {short_piece(best_after, targets[0])}." if targets else '.')
            return {'theme': 'Resolve the attack',
                    'played': f"Leaves your {short_piece(after, best_move.from_square)} under attack by the {short_piece(before, captured_square)}.",
                    'best': best, 'lesson': 'Resolve the pressure on a vulnerable piece before starting a separate attack.',
                    'evidence': [f"The {short_piece(before, captured_square)} attacks {chess.square_name(best_move.from_square)} before your move."],
                    'squares': [chess.square_name(best_move.from_square), chess.square_name(captured_square)]}
    if before.piece_at(best_move.from_square).piece_type == chess.PAWN:
        targets = [sq for sq in attacks(best_after, best_move.to_square)
                   if best_after.piece_at(sq) and best_after.piece_at(sq).color != color
                   and best_after.piece_at(sq).piece_type == chess.PAWN]
        if targets:
            target = targets[0]
            central = any(chess.square_file(square) in (3, 4) for square in (target, best_move.to_square))
            area = 'central' if central else ('queenside' if chess.square_file(target) < 3 else 'kingside')
            return {'theme': 'Challenge the centre' if central else 'Challenge the pawn structure',
                    'played': f"Misses the pawn break {best_san} against {chess.square_name(target)}.",
                    'best': f"{best_san} attacks the pawn on {chess.square_name(target)}, creating an immediate {area} pawn tension.",
                    'lesson': 'Before a quiet move, compare pawn breaks against the opponent’s structure.',
                    'evidence': [f"After {best_san}, your pawn attacks {chess.square_name(target)}."],
                    'squares': [chess.square_name(target), chess.square_name(best_move.to_square)]}
    return None


def escape_comparison(before, after, best_after, best_move):
    if after.is_check():
        # The opponent must answer check; the attacked piece can move next turn.
        return None
    color = before.turn
    origin = best_move.from_square
    piece = before.piece_at(origin)
    if piece.piece_type < chess.KNIGHT or after.piece_at(origin) != piece:
        return None
    attackers = guards(before, not color, origin) & guards(after, not color, origin)
    attackers = [sq for sq in attackers if before.piece_at(sq).piece_type == chess.PAWN]
    if not attackers or guards(best_after, not color, best_move.to_square) & set(best_after.pieces(chess.PAWN, not color)):
        return None
    attacker = attackers[0]
    return {'theme': 'Resolve the attack',
            'played': f"Leaves the {short_piece(after, origin)} attacked by the pawn on {chess.square_name(attacker)}.",
            'best': f"{before.san(best_move)} moves that {chess.piece_name(piece.piece_type)} out of the pawn's attack. {concise_effect(before, best_move)}",
            'lesson': 'Before taking elsewhere, check whether an attacked piece still needs a move.',
            'evidence': [f"The pawn attacks {chess.square_name(origin)} before and after your move."], 'squares': [chess.square_name(origin), chess.square_name(attacker)]}


def pawn_prevention(before, after, best_after, best_move):
    color = before.turn
    if before.piece_at(best_move.from_square).piece_type != chess.PAWN or before.is_capture(best_move):
        return None
    new_control = attacks(best_after, best_move.to_square) - attacks(before, best_move.from_square)
    for enemy_move in after.legal_moves:
        enemy = after.piece_at(enemy_move.from_square)
        if enemy_move.to_square not in new_control or enemy.piece_type not in (chess.KNIGHT, chess.BISHOP) or after.is_capture(enemy_move):
            continue
        probe = after.copy()
        enemy_san = probe.san(enemy_move)
        probe.push(enemy_move)
        targets = [sq for sq in attacks(probe, enemy_move.to_square) if probe.piece_at(sq) and probe.piece_at(sq).color == color and probe.piece_at(sq).piece_type >= chess.KNIGHT]
        if not targets or enemy_move not in best_after.legal_moves:
            continue
        defended = best_after.copy()
        defended.push(enemy_move)
        captures = [move for move in defended.legal_moves if move.to_square == enemy_move.to_square and defended.piece_at(move.from_square).piece_type == chess.PAWN and defended.is_capture(move)]
        if not captures:
            continue
        target = max(targets, key=lambda sq: probe.piece_at(sq).piece_type)
        best_san = before.san(best_move)
        return {'theme': 'Prevent the opponent’s plan',
                'played': f"Leaves {enemy_san} available to attack your {short_piece(probe, target)}.",
                'best': f"{best_san} controls {chess.square_name(enemy_move.to_square)}: {enemy_san} can then be met by {defended.san(captures[0])}.",
                'lesson': 'A useful quiet pawn move can deny an attacking square before a threat arrives.',
                'evidence': [f"{best_san} {enemy_san} {defended.san(captures[0])} is a legal illustration, not a forced line."],
                'squares': [chess.square_name(enemy_move.to_square), chess.square_name(target)]}
    return None


def exchange_comparison(before, after, best_after, best_move, replies):
    if not replies:
        return None
    reply = replies[0]
    target = reply['move'].to_square
    victim = after.piece_at(target)
    if not victim or not after.is_capture(reply['move']):
        return None
    traded = after.copy()
    traded.push(reply['move'])
    if victim.piece_type == chess.ROOK and not best_after.pieces(chess.QUEEN, before.turn) and not traded.pieces(chess.ROOK, before.turn) and traded.pieces(chess.ROOK, not before.turn):
        captured = before.piece_at(target)
        if captured and captured.piece_type == chess.ROOK and best_after.pieces(chess.ROOK, before.turn):
            return {'theme': 'Preserve counterplay',
                    'played': "Exchanges your last rook while the opponent still keeps a rook, removing your main source of counterplay.",
                    'best': f"{before.san(best_move)} keeps your remaining rook on the board instead of trading it away.",
                    'lesson': 'When down a rook, check whether an exchange removes all your active play.',
                    'evidence': ['After the engine recapture, you have no rook or queen; the opponent still has a rook.'], 'squares': [chess.square_name(target)]}
    if victim.piece_type != chess.QUEEN or not any(move.to_square == target and traded.is_capture(move) for move in traded.legal_moves):
        return None
    for square in after.pieces(chess.PAWN, before.turn):
        if guards(after, not before.turn, square) and guards(best_after, before.turn, square) - guards(after, before.turn, square):
            return {'theme': 'Trade only after defending',
                    'played': f"Offers a queen exchange instead of adding a defender to your attacked pawn on {chess.square_name(square)}.",
                    'best': f"{before.san(best_move)} adds a defender to {chess.square_name(square)} and keeps queens on the board.",
                    'lesson': 'Before exchanging queens, check which pawn your opponent’s rooks can attack next.',
                    'evidence': [f"{reply['san']} can be recaptured: the problem is not losing a queen for nothing."], 'squares': [chess.square_name(square)]}
    return None


def recapture_comparison(before, after, played_move, best_after, best_move):
    if not before.is_capture(played_move) or not before.is_capture(best_move) or played_move.to_square != best_move.to_square:
        return None
    color = before.turn
    for target in attacks(best_after, best_move.to_square):
        enemy = best_after.piece_at(target)
        if not enemy or enemy.color == color or enemy.piece_type not in (chess.ROOK, chess.QUEEN):
            continue
        if target in attacks(after, played_move.to_square):
            continue
        guarded = [sq for sq in best_after.pieces(chess.PAWN, color)
                   if guards(best_after, not color, sq) and best_move.to_square in guards(best_after, color, sq)]
        best = f"{before.san(best_move)} attacks the {short_piece(best_after, target)}"
        best += f" and defends {chess.square_name(guarded[0])}." if guarded else ', gaining a tempo.'
        return {'theme': 'Choose the right recapture',
                'played': f"Recaptures with the {chess.piece_name(before.piece_at(played_move.from_square).piece_type)}, missing the {chess.piece_name(before.piece_at(best_move.from_square).piece_type)}'s attack on {chess.square_name(target)}.",
                'best': best, 'lesson': 'When two pieces can recapture, compare the threats they create after landing.',
                'evidence': [f"Both recaptures are legal on {chess.square_name(best_move.to_square)}."], 'squares': [chess.square_name(target), chess.square_name(best_move.to_square)]}
    played_piece = before.piece_at(played_move.from_square)
    best_piece = before.piece_at(best_move.from_square)
    if played_piece.piece_type == chess.KNIGHT and best_piece.piece_type == chess.PAWN:
        for advance in after.legal_moves:
            advancing_piece = after.piece_at(advance.from_square)
            if advancing_piece.piece_type != chess.PAWN or after.is_capture(advance) or advance.promotion:
                continue
            challenged = after.copy()
            challenged.push(advance)
            if played_move.to_square not in attacks(challenged, advance.to_square) or advance not in best_after.legal_moves:
                continue
            defended = best_after.copy()
            defended.push(advance)
            answer = chess.Move(best_move.to_square, advance.to_square)
            if answer not in defended.legal_moves or not defended.is_capture(answer):
                continue
            opponent = 'White' if not color else 'Black'
            advance_san = after.san(advance)
            best_san = before.san(best_move)
            controls = joined(chess.square_name(square) for square in sorted(attacks(best_after, best_move.to_square)))
            best = f"Recaptures with the {chess.square_name(best_move.from_square)[0]}-pawn, controlling {controls}"
            king = best_after.king(color)
            shields = [square for square in attacks(best_after, played_move.from_square)
                       if best_after.piece_at(square) == chess.Piece(chess.PAWN, color)
                       and square in chess.SquareSet(chess.BB_KING_ATTACKS[king])]
            best += (f"; your knight stays on {chess.square_name(played_move.from_square)} to defend {chess.square_name(sorted(shields)[0])}."
                     if shields else f", keeping your knight on {chess.square_name(played_move.from_square)}.")
            return {'theme': 'Recapture choice',
                    'played': f"Recaptures with the knight; {opponent} can chase it with {advance_san}.",
                    'best': best,
                    'lesson': 'Compare pawn control and which piece can be chased when choosing a recapture.',
                    'evidence': [f"{before.san(played_move)} {advance_san} is legal: the pawn attacks the knight on {chess.square_name(played_move.to_square)}.",
                                 f"After {best_san} {advance_san}, {defended.san(answer)} is available; this is an illustration, not a forced line."],
                    'comparison_line': [best_san, advance_san, defended.san(answer)],
                    'squares': [chess.square_name(played_move.to_square), chess.square_name(advance.to_square)]}
    return None


def exchange_fork_comparison(before, after, played_move, best_after, best_move, replies, best_line):
    """Prefer a verified major-piece fork to an incidental pawn-shield change."""
    if not replies or not after.is_capture(replies[0]['move']) or replies[0]['move'].to_square != played_move.to_square:
        return None
    offered = after.piece_at(played_move.to_square)
    if best_after.piece_at(played_move.to_square) == offered:
        return None
    for index, step in enumerate(replies[:5]):
        if step['before'].turn == before.turn:
            continue
        forked = step['before'].copy()
        forked.push(step['move'])
        targets = major_fork_targets(forked, step['move'].to_square)
        if not targets:
            continue
        # Only name pieces that were already present: no invented PV targets.
        targets = [target for target in targets if after.piece_at(target) == forked.piece_at(target)]
        if len(targets) < 2:
            continue
        line = ' '.join(reply['san'] for reply in replies[:index + 1])
        exchange = (index >= 2 and after.piece_at(replies[0]['move'].from_square).piece_type == offered.piece_type
                    and replies[1]['before'].is_capture(replies[1]['move'])
                    and replies[1]['move'].to_square == played_move.to_square)
        context = f" after the {chess.piece_name(offered.piece_type)} exchange" if exchange else ' in the engine line'
        played = f"Allows {step['san']}{context}, forking your {short_piece(forked, targets[0])} and {short_piece(forked, targets[1])}."
        kept = best_after.piece_at(played_move.from_square) == before.piece_at(played_move.from_square)
        best = (f"Keeps your {short_piece(best_after, played_move.from_square)} away from that exchange. " if kept else '') + best_purpose(before, best_move, best_line)
        return {'theme': 'Avoid the fork', 'played': played, 'best': best,
                'lesson': 'After an exchange, check whether a knight can attack your queen and rook together.',
                'evidence': [f"{before.san(played_move)} {line} is a legal engine continuation, not a forced line."],
                'squares': [chess.square_name(target) for target in targets[:2]]}
    return None


def exchange_cost(before, played_move, replies, best_move, best_line):
    """A queen exchange can still lose the piece used for the recapture."""
    if len(replies) < 3 or before.piece_at(played_move.from_square).piece_type != chess.QUEEN:
        return None
    take, recap, loss = replies[:3]
    if not take['before'].is_capture(take['move']) or take['move'].to_square != played_move.to_square:
        return None
    if not recap['before'].is_capture(recap['move']) or recap['move'].to_square != take['move'].to_square:
        return None
    if recap['before'].piece_at(recap['move'].to_square).piece_type != chess.QUEEN:
        return None
    if not loss['before'].is_capture(loss['move']) or loss['move'].to_square != recap['move'].to_square:
        return None
    victim = loss['before'].piece_at(loss['move'].to_square)
    if victim.piece_type not in (chess.KNIGHT, chess.BISHOP, chess.ROOK):
        return None
    lost = loss['before'].copy()
    lost.push(loss['move'])
    if any(move.to_square == loss['move'].to_square and lost.is_capture(move) for move in lost.legal_moves):
        return None
    return {'theme': 'Exchange cost',
            'played': f"Trades queens, then loses your {short_piece(loss['before'], loss['move'].to_square)} to {loss['san']}.",
            'best': best_purpose(before, best_move, best_line),
            'lesson': 'Count what remains after every recapture, not just the queens being traded.',
            'evidence': ['The engine continuation is ' + ' '.join([before.san(played_move)] + [step['san'] for step in replies[:3]]) + '.'],
            'squares': [chess.square_name(loss['move'].to_square)]}


def king_shield_comparison(before, after, best_after, best_move, replies, best_line):
    color = before.turn
    king = before.king(color)
    if chess.square_file(king) not in (1, 2, 6, 7) or after.king(color) != king:
        return None
    shield_rank = chess.square_rank(king) + (1 if color else -1)
    if not 0 <= shield_rank <= 7:
        return None
    shield = [chess.square(file, shield_rank) for file in range(max(0, chess.square_file(king) - 1), min(7, chess.square_file(king) + 1) + 1)
              if before.piece_at(chess.square(file, shield_rank)) == chess.Piece(chess.PAWN, color)]
    for step in replies[:3]:
        move = step['move']
        if step['before'].turn != color or move.from_square not in shield:
            continue
        if step['before'].piece_at(move.from_square).piece_type != chess.PAWN or not step['before'].is_capture(move):
            continue
        if best_after.piece_at(move.from_square) != chess.Piece(chess.PAWN, color):
            continue
        # Compare legal continuations over the same number of plies. Merely leaving
        # the pawn at home on the first move does not prevent a later recapture.
        horizon = replies.index(step) + 2
        if len(best_line) < horizon:
            continue
        best_following = before.copy()
        for best_step in best_line[:horizon]:
            best_following.push(best_step['move'])
        if best_following.piece_at(move.from_square) != chess.Piece(chess.PAWN, color):
            continue
        square = chess.square_name(move.from_square)
        return {'theme': 'King pawn shield',
                'played': f"Allows a line with {step['san']}, removing the {square} pawn shield beside your king on {chess.square_name(king)}.",
                'best': f"In the engine line, {before.san(best_move)} keeps the {square} pawn shield intact. {concise_effect(before, best_move)}",
                'lesson': 'Before a pawn exchange near your king, check which shielding pawn must leave its file.',
                'evidence': ['This pawn recapture occurs in the engine line; it is not asserted to be forced.'], 'squares': [square, chess.square_name(king)]}
    return None


def continuation_purpose(before, best_move, best_line):
    """Use a concrete goal in the legal PV when the first move is quiet."""
    color = before.turn
    exchange = exchange_continuation(before, best_line)
    if exchange:
        return exchange['text']
    capture_trade = queen_capture_trade(before, best_move)
    if capture_trade:
        return capture_trade['text']
    trade = queen_pawn_trade(before, best_move)
    if trade:
        return trade['text']
    destination = best_move.to_square
    for index, step in enumerate(best_line[1:], 1):
        move = step['move']
        if step['before'].turn != color and step['before'].is_capture(move) and move.to_square == destination:
            break
        if step['before'].turn != color or move.from_square != destination:
            continue
        destination = move.to_square
        follow = step['before'].copy()
        follow.push(move)
        targets = [sq for sq in attacks(follow, destination)
                   if follow.piece_at(sq) and follow.piece_at(sq).color != color
                   and follow.piece_at(sq).piece_type in (chess.QUEEN, chess.ROOK)]
        if targets:
            target = max(targets, key=lambda sq: follow.piece_at(sq).piece_type)
            return f"In the engine line, {before.san(best_move)} follows {best_line[index - 1]['san']} with {step['san']}, attacking the {short_piece(follow, target)}."
        if follow.is_check():
            return f"In the engine line, {before.san(best_move)} leads to {step['san']}, checking the king on {chess.square_name(follow.king(follow.turn))}."
    return best_purpose(before, best_move, best_line)


def reply_purpose(after, replies):
    """Describe captures with their recapture context, rather than imply a free loss."""
    first = replies[0]
    move = first['move']
    victim = after.piece_at(move.to_square)
    attacker = after.piece_at(move.from_square)
    opponent = 'White' if after.turn else 'Black'
    if after.is_capture(move) and victim and victim.piece_type >= chess.KNIGHT:
        traded = after.copy()
        traded.push(move)
        recaptures = [capture for capture in traded.legal_moves
                      if capture.to_square == move.to_square and traded.is_capture(capture)]
        values = {chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330, chess.ROOK: 500, chess.QUEEN: 900}
        previous = after.copy()
        last = previous.pop() if previous.move_stack else None
        already_taken = previous.piece_at(last.to_square) if last and previous.is_capture(last) else None
        paid_for = already_taken and values.get(already_taken.piece_type, 0) >= values[victim.piece_type] - 60
        if recaptures and not paid_for and values[victim.piece_type] - values[attacker.piece_type] >= 150:
            recap = replies[1]['san'] if len(replies) > 1 and replies[1]['move'] in recaptures else traded.san(recaptures[0])
            return f"Allows {first['san']}; {recap} would trade your {chess.piece_name(victim.piece_type)} for a {chess.piece_name(attacker.piece_type)}."
        if len(replies) > 1 and replies[1]['move'] in recaptures:
            if attacker.piece_type == victim.piece_type:
                return f"Offers a {chess.piece_name(victim.piece_type)} exchange: {opponent} can play {first['san']}; {replies[1]['san']} recaptures."
            return f"Allows {opponent} to play {first['san']}, taking your {short_piece(after, move.to_square)}; {replies[1]['san']} recaptures."
        if recaptures:
            return f"Allows {opponent} to play {first['san']}, taking your {short_piece(after, move.to_square)}; {traded.san(recaptures[0])} can recapture."
    return f"{opponent} could play {first['san']}."


def checking_exchange(before, after, played_move, best_move, best_line, replies):
    """A fair checking exchange does not leave the other knight immediately lost."""
    mover = before.piece_at(played_move.from_square)
    victim = before.piece_at(played_move.to_square)
    if not after.is_check() or not victim or mover.piece_type not in (chess.KNIGHT, chess.BISHOP) or victim.piece_type not in (chess.KNIGHT, chess.BISHOP) or not replies:
        return None
    recapture = replies[0]
    if recapture['move'].to_square != played_move.to_square or not after.is_capture(recapture['move']):
        return None
    played = pawn_exchange_structure(before, played_move, {'move_uci': recapture['move'].uci()}) or f"Trades your {chess.piece_name(mover.piece_type)} for a {chess.piece_name(victim.piece_type)} with check; {recapture['san']} recaptures."
    if len(replies) > 1:
        retreat = replies[1]
        piece = retreat['before'].piece_at(retreat['move'].from_square)
        if piece and piece.piece_type in (chess.KNIGHT, chess.BISHOP) and retreat['move'].from_square != played_move.to_square:
            enemy_pawns = set(retreat['before'].pieces(chess.PAWN, not before.turn))
            if guards(retreat['before'], not before.turn, retreat['move'].from_square) & enemy_pawns:
                note = f" The {chess.square_name(retreat['move'].from_square)}-{chess.piece_name(piece.piece_type)} can still retreat with {retreat['san']}."
                if len((played + note).split()) <= 30:
                    played += note
    best_after = before.copy()
    best_after.push(best_move)
    best = best_purpose(before, best_move, best_line)
    # A knight departure can uncover a useful bishop attack as well as create its own.
    for bishop in before.pieces(chess.BISHOP, before.turn):
        targets = attacks(best_after, bishop) - attacks(before, bishop)
        targets = [sq for sq in targets if best_after.piece_at(sq) and best_after.piece_at(sq).color != before.turn and best_after.piece_at(sq).piece_type != chess.KING]
        if targets:
            effect = concise_effect(before, best_move).rstrip('.')
            best = f"{before.san(best_move)} {effect[0].lower() + effect[1:]} and opens the bishop on {chess.square_name(bishop)} against {chess.square_name(targets[0])}."
            break
    return {'theme': 'Checking exchange', 'played': played, 'best': best,
            'lesson': 'A checking capture can be a fair exchange. Compare piece activity after the recapture.',
            'evidence': ['The check must be answered before the opponent can make a separate capture.',
                         'The knight and bishop exchange does not lose a whole piece.'],
            'squares': [chess.square_name(played_move.to_square)]}


def mate_prevention(before, after, played_move, best_after, best_move, replies, played_text):
    """Prove the alternative supplies a legal capture of the mating attacker."""
    if not replies:
        return None
    reply = replies[0]['move']
    mated = after.copy()
    mated.push(reply)
    if not mated.is_checkmate() or reply not in best_after.legal_moves:
        return None
    defended = best_after.copy()
    reply_san = defended.san(reply)
    defended.push(reply)
    saves = [save for save in defended.legal_moves if defended.is_capture(save) and save.to_square == reply.to_square]
    if not saves:
        return None
    # Prefer a newly available rook/bishop defence over the piece that stayed put.
    saves.sort(key=lambda save: (best_move.from_square not in chess.SquareSet(chess.between(save.from_square, save.to_square)), save.uci()))
    save = saves[0]
    save_san = defended.san(save)
    best_san = before.san(best_move)
    cleared = best_move.from_square in chess.SquareSet(chess.between(save.from_square, save.to_square))
    best = (f"{best_san} clears {chess.square_name(best_move.from_square)}, letting your {short_piece(defended, save.from_square)} answer {reply_san} with {save_san}."
            if cleared else f"{best_san} makes {save_san} available against {reply_san}, preventing that checkmate.")
    mover = before.piece_at(played_move.from_square)
    if reply.to_square in attacks(before, played_move.from_square) and reply.to_square not in attacks(after, played_move.to_square):
        played_text = f"Stops defending {chess.square_name(reply.to_square)} with your {chess.piece_name(mover.piece_type)}, allowing {after.san(reply)}."
    return {'theme': 'Prevent checkmate', 'played': played_text, 'best': best,
            'lesson': 'Before moving a defender, check whether your opponent can reach your back rank.',
            'evidence': [f"{best_san} {reply_san} {save_san} is legal: the mating queen can be captured."],
            'comparison_line': [best_san, reply_san, save_san], 'squares': [chess.square_name(reply.to_square)]}


def apply_teaching(before, played_move, best_info, reply_info, classification, explanation):
    """Prefer a verified cause-and-alternative pair over a mechanical move effect."""
    after = before.copy()
    after.push(played_move)
    best_move = None
    try:
        best_move = chess.Move.from_uci((best_info or {}).get('move_uci', ''))
        if best_move not in before.legal_moves:
            best_move = None
    except (ValueError, TypeError):
        pass
    played_san = before.san(played_move)
    replies = legal_line(after, reply_info)
    best_line = legal_line(before, best_info)
    teaching = {'theme': '', 'lesson': '', 'evidence': [], 'squares': [],
                'label': 'What you missed' if classification in PROBLEM_MOVES else 'Why this move',
                'played_line': [played_san] + [step['san'] for step in replies[:4]] if replies else []}
    if not best_move or after.is_game_over():
        explanation['teaching'] = teaching
        return explanation
    best_after = before.copy()
    best_after.push(best_move)
    different = played_move != best_move
    problem = classification in PROBLEM_MOVES
    best_san = before.san(best_move)
    cause = checking_exchange(before, after, played_move, best_move, best_line, replies) if different else None

    # Preserve already specific tactical descriptions, including mate and lost guards.
    direct = explanation['why_played'].startswith(('Allows ', 'Removes '))
    if different and direct:
        cause = mate_prevention(before, after, played_move, best_after, best_move, replies, explanation['why_played'])
    if different and not direct and not cause:
        cause = pawn_hole_comparison(before, after, played_move, best_after, best_move)
    if different and not direct and not cause:
        cause = recapture_comparison(before, after, played_move, best_after, best_move)
    if different and problem and not direct and not cause:
        cause = escape_comparison(before, after, best_after, best_move)
    if different and problem and not direct and not cause:
        cause = attack_comparison(before, after, played_move, best_after, best_move, replies, best_line)
    if different and problem and not direct and not cause:
        cause = exchange_fork_comparison(before, after, played_move, best_after, best_move, replies, best_line)
    if different and problem and not direct and not cause:
        cause = exchange_cost(before, played_move, replies, best_move, best_line)
    if different and problem and not direct and not cause:
        cause = king_shield_comparison(before, after, best_after, best_move, replies, best_line)
    if different and problem and not direct and not cause:
        cause = pawn_prevention(before, after, best_after, best_move)
    if different and problem and not direct and not cause:
        cause = exchange_comparison(before, after, best_after, best_move, replies)
    if different and problem and not direct and not cause and replies:
        reply = replies[0]
        target = reply['move'].to_square
        victim = after.piece_at(target)
        if after.is_capture(reply['move']) and victim and victim.color == before.turn and victim.piece_type >= chess.KNIGHT:
            captured_position = after.copy()
            captured_position.push(reply['move'])
            recaptures = [move for move in captured_position.legal_moves if move.to_square == target and captured_position.is_capture(move)]
            captured_by_played = before.piece_at(played_move.to_square) if before.is_capture(played_move) else None
            values = {chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330, chess.ROOK: 500, chess.QUEEN: 900}
            paid_for = captured_by_played and values.get(captured_by_played.piece_type, 0) >= values.get(victim.piece_type, 0) - 60
            if not recaptures and not paid_for:
                cause = {'theme': 'Piece safety', 'played': f"Leaves your {short_piece(after, target)} to {reply['san']} with no immediate recapture.",
                     'best': best_purpose(before, best_move, best_line),
                     'lesson': 'Check what your opponent can capture before improving another piece.',
                     'evidence': [f"The engine answers {played_san} with {reply['san']}."], 'squares': [chess.square_name(target)]}
    if different and problem and not direct and not cause and before.is_castling(best_move):
        cause = {'theme': 'King safety', 'played': f"Leaves your king on {chess.square_name(after.king(before.turn))} instead of using the available castling move.",
                 'best': best_purpose(before, best_move, best_line),
                 'lesson': 'When castling is available, compare king safety before starting another plan.',
                 'evidence': [f"{best_san} is legal in the original position."], 'squares': [chess.square_name(after.king(before.turn))]}
    if different and not direct and not cause:
        best_piece = before.piece_at(best_move.from_square)
        moved_piece = before.piece_at(played_move.from_square)
        if best_piece.piece_type == chess.BISHOP and moved_piece.piece_type == chess.BISHOP:
            enemy_knights = guards(after, not before.turn, played_move.to_square) & set(after.pieces(chess.KNIGHT, not before.turn))
            if enemy_knights and not (guards(best_after, not before.turn, best_move.to_square) & set(best_after.pieces(chess.KNIGHT, not before.turn))):
                knight = min(enemy_knights)
                capture = chess.Move(knight, played_move.to_square)
                if capture in after.legal_moves:
                    cause = {'theme': 'Bishop pair', 'played': f"Offers your bishop on {chess.square_name(played_move.to_square)} to the knight on {chess.square_name(knight)} via {after.san(capture)}.",
                             'best': f"{best_san} develops the bishop away from that knight's attack" + (f" and makes {available_castling(best_after, before.turn)[0]} available." if available_castling(best_after, before.turn) else '.'),
                             'lesson': 'Do not offer a useful bishop for a knight without a concrete benefit.',
                             'evidence': ['A knight capture is legal; it is an exchange opportunity, not a forced loss.'],
                             'squares': [chess.square_name(knight), chess.square_name(played_move.to_square)]}
        elif (problem and not before.is_castling(played_move)
              and best_piece.piece_type in (chess.KNIGHT, chess.BISHOP)
              and chess.square_rank(best_move.from_square) == (0 if before.turn else 7)
              and after.piece_at(best_move.from_square) == best_piece
              and before.has_castling_rights(before.turn) and after.has_castling_rights(before.turn)
              and set(available_castling(best_after, before.turn)) - set(available_castling(before, before.turn))
              and any(after.has_kingside_castling_rights(before.turn) if castle == 'O-O' else after.has_queenside_castling_rights(before.turn)
                      for castle in set(available_castling(best_after, before.turn)) - set(available_castling(before, before.turn)))
              and not available_castling(after, before.turn)):
            cause = {'theme': 'Development', 'played': f"Leaves {short_piece(after, best_move.from_square)} undeveloped, so castling is still blocked.",
                     'best': best_purpose(before, best_move, best_line),
                     'lesson': 'Develop with a purpose: free the king to castle, rather than spend a move elsewhere.',
                     'evidence': [f"{best_san} makes {available_castling(best_after, before.turn)[0]} legal."], 'squares': [chess.square_name(best_move.from_square)]}
    if cause:
        explanation['why_played'] = cause.pop('played')
        explanation['why_best'] = cause.pop('best')
        teaching.update(cause)
        if not problem:
            teaching['label'] = 'Trade-off'
    elif different and problem and not direct:
        # A concrete alternative is honest when the exact causal motif is unverified.
        purpose = continuation_purpose(before, best_move, best_line)
        material_reply = (replies and after.is_capture(replies[0]['move']) and after.piece_at(replies[0]['move'].to_square)
                          and after.piece_at(replies[0]['move'].to_square).piece_type >= chess.KNIGHT)
        if before.is_capture(played_move) and material_reply and replies[0]['move'].to_square == played_move.to_square:
            victim = before.piece_at(played_move.to_square)
            mover = before.piece_at(played_move.from_square)
            if victim and victim.piece_type == mover.piece_type:
                material_reply = False
        explanation['why_played'] = reply_purpose(after, replies) if material_reply else concise_effect(before, played_move, reply_info)
        explanation['why_best'] = purpose
        teaching.update({'theme': 'Compare plans', 'label': 'Main effect',
                         'lesson': 'Compare the engine line with your line; the evaluation alone does not establish the cause.',
                         'evidence': ['No specific tactical loss or structural cause was verified for this move.']})
    elif different and not direct:
        explanation['why_best'] = best_purpose(before, best_move, best_line)
    exchange = exchange_continuation(before, best_line)
    trade = exchange or queen_capture_trade(before, best_move) or queen_pawn_trade(before, best_move) or king_flight(before, best_move)
    if trade and not different:
        explanation['why_played'] = trade['text']
        explanation['why_best'] = trade['text']
        teaching['theme'] = 'Exchange payoff' if exchange or before.is_capture(best_move) else 'King escape' if before.piece_at(best_move.from_square).piece_type == chess.PAWN else 'Pawn trade'
    if trade and explanation['why_best'] == trade['text']:
        teaching['comparison_line'] = trade['line']
        teaching['comparison_label'] = trade['label']
        teaching['best_contingency'] = True
        teaching['evidence'].append('This is a legal illustration; Black and White can choose other replies.')
    if direct and teaching['theme'] != 'Prevent checkmate':
        teaching['theme'] = 'Tactical consequence'
        teaching['lesson'] = 'Before moving a defender, check what becomes capturable.' if explanation['why_played'].startswith('Removes ') else 'Check the opponent’s forcing reply before choosing your move.'
    if (best_info or {}).get('mate') is not None and best_info['mate'] < 0:
        teaching['evidence'].append('Stockfish already finds forced mate against you before this move; the alternative may only delay it.')
    explanation['what_it_prevents_or_creates'] = explanation['why_played']
    explanation['teaching'] = teaching
    return explanation
