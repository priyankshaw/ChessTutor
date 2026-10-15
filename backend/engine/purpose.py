"""Complete a short move effect with one verified purpose, never a defence list."""
import chess

from .move_evidence import attacks, concise_effect, defense_changes, escape_attack, exposed_line, guards, immediate_recapture, joined, king_flight, major_fork_targets, moved_pawn_defense, pawn_exchange_structure, promotion_purpose, short_piece, useful_defense


def move_label(board, san):
    return san if board.turn else f'...{san}'


def capture_purpose(before, move, after, reply_info=None):
    """Explain the material or activity purpose without narrating a routine reply."""
    mover = before.piece_at(move.from_square)
    captured_square = move.to_square + (-8 if mover.color else 8) if before.is_en_passant(move) else move.to_square
    victim = before.piece_at(captured_square)
    values = {chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330, chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 20000}
    previous = before.copy()
    last = previous.pop() if previous.move_stack else None
    recapture = last and previous.is_capture(last) and last.to_square == move.to_square
    if major_fork_targets(after, move.to_square):
        return concise_effect(before, move)
    reply = immediate_recapture(before, move, reply_info)
    if reply and mover.piece_type == victim.piece_type == chess.QUEEN:
        return concise_effect(before, move, reply_info)
    if recapture:
        if last.promotion:
            return f"Removes the promoted {chess.piece_name(victim.piece_type)} on {chess.square_name(captured_square)}."
        previous_victim = previous.piece_at(last.to_square)
        if previous.is_en_passant(last):
            previous_victim = chess.Piece(chess.PAWN, not previous.turn)
        earlier = previous.copy()
        own_previous = earlier.pop() if earlier.move_stack else None
        continuing_exchange = own_previous and own_previous.to_square == move.to_square and earlier.is_capture(own_previous)
        gain = values[victim.piece_type] - values[previous_victim.piece_type]
        if abs(gain) >= 150 and not continuing_exchange:
            if gain < 0:
                return f"Recaptures the {chess.piece_name(victim.piece_type)}; the exchange costs a {chess.piece_name(previous_victim.piece_type)} for a {chess.piece_name(victim.piece_type)}."
            return f"Trades your {chess.piece_name(previous_victim.piece_type)} for a {chess.piece_name(victim.piece_type)}, gaining material."
        new_targets = [square for square in attacks(after, move.to_square) - attacks(before, move.from_square)
                       if after.piece_at(square) and after.piece_at(square).color != mover.color
                       and chess.KNIGHT <= after.piece_at(square).piece_type <= chess.QUEEN]
        if new_targets:
            target = max(new_targets, key=lambda square: after.piece_at(square).piece_type)
            return f"Recaptures the {chess.piece_name(victim.piece_type)} and attacks the {short_piece(after, target)}."
        if mover.piece_type == chess.PAWN:
            doubled = sorted(after.pieces(chess.PAWN, mover.color) & chess.SquareSet(chess.BB_FILES[chess.square_file(move.to_square)]))
            if len(doubled) > 1:
                neighbour = min((square for square in doubled if square != move.to_square), key=lambda square: abs(square - move.to_square))
                squares = joined(chess.square_name(square) for square in sorted((move.to_square, neighbour)))
                return f"Recaptures the {chess.piece_name(victim.piece_type)}, leaving doubled pawns on {squares}."
            supports = [square for square in attacks(after, move.to_square)
                        if after.piece_at(square) == chess.Piece(chess.PAWN, mover.color)
                        and chess.square_file(square) in (3, 4)]
            if supports:
                return f"Recaptures the {chess.piece_name(victim.piece_type)} and supports your central pawn on {chess.square_name(supports[0])}."
            if move.to_square in (chess.D4, chess.E4, chess.D5, chess.E5):
                controls = joined(chess.square_name(square) for square in sorted(attacks(after, move.to_square)))
                return f"Recaptures on {chess.square_name(move.to_square)}, giving your pawn control of {controls}."
        return f"Recaptures the {short_piece(before, captured_square)}."
    if values[mover.piece_type] - values[victim.piece_type] >= 150:
        for reply in after.legal_moves:
            if reply.to_square != move.to_square or not after.is_capture(reply):
                continue
            following = after.copy()
            following.push(reply)
            if any(recapture.to_square == move.to_square and following.is_capture(recapture) for recapture in following.legal_moves):
                continue
            text = f"Offers your {chess.piece_name(mover.piece_type)} for the {short_piece(before, captured_square)}."
            line = (reply_info or {}).get('pv_uci') or (reply_info or {}).get('pv_san') or []
            if len(line) > 1:
                try:
                    first = chess.Move.from_uci(line[0]) if (reply_info or {}).get('pv_uci') else after.parse_san(line[0])
                    next_move = chess.Move.from_uci(line[1]) if (reply_info or {}).get('pv_uci') else following.parse_san(line[1])
                    if first == reply and next_move in following.legal_moves:
                        continuation_san = following.san(next_move)
                        continuation = following.copy()
                        continuation.push(next_move)
                        queens = [square for square in attacks(continuation, next_move.to_square)
                                  if continuation.piece_at(square) == chess.Piece(chess.QUEEN, not mover.color)]
                        if queens:
                            text = f"Offers your {chess.piece_name(mover.piece_type)} for a {chess.piece_name(victim.piece_type)}; in the engine line, {continuation_san} attacks the queen on {chess.square_name(queens[0])}."
                except ValueError:
                    pass
            return text
    if mover.piece_type == victim.piece_type == chess.PAWN and chess.square_file(captured_square) in (3, 4):
        return f"Removes the opponent's central pawn on {chess.square_name(captured_square)}."
    return concise_effect(before, move)


def prevention_purpose(before, move):
    """Prove a pawn's control stops an immediate or one-preparation attacking plan.

    Every illustration includes alternating legal moves. Preparations are labelled
    as future plans, not asserted to be the opponent's best or forced reply.
    """
    pawn = before.piece_at(move.from_square)
    if pawn.piece_type != chess.PAWN or before.is_capture(move):
        return None
    after = before.copy()
    after.push(move)
    controls = attacks(after, move.to_square) - attacks(before, move.from_square)
    candidates = []
    for landing in sorted(controls):
        if after.piece_at(landing):
            continue
        for origin in sorted(after.pieces(chess.BISHOP, after.turn) | after.pieces(chess.KNIGHT, after.turn)):
            piece = after.piece_at(origin)
            arrival = chess.Move(origin, landing)
            paths = []
            if arrival in after.legal_moves:
                paths.append((after, arrival, [], False))
            else:
                preparations = []
                if piece.piece_type == chess.BISHOP:
                    if abs(chess.square_rank(origin) - chess.square_rank(landing)) != abs(chess.square_file(origin) - chess.square_file(landing)):
                        continue
                    blockers = chess.SquareSet(chess.between(origin, landing) & after.occupied)
                    if len(blockers) != 1:
                        continue
                    blocker = next(iter(blockers))
                    if after.piece_at(blocker) != chess.Piece(chess.PAWN, after.turn):
                        continue
                    preparations = [prep for prep in after.legal_moves if prep.from_square == blocker and not after.is_capture(prep)]
                else:
                    preparations = [prep for prep in after.legal_moves if prep.from_square == origin
                                    and not after.is_capture(prep)
                                    and landing in chess.SquareSet(chess.BB_KNIGHT_ATTACKS[prep.to_square])
                                    and not (guards(after, pawn.color, prep.to_square) & set(after.pieces(chess.PAWN, pawn.color)))]
                for prep in preparations:
                    ready = after.copy()
                    prep_san = ready.san(prep)
                    ready.push(prep)
                    attacker_origin = prep.to_square if piece.piece_type == chess.KNIGHT else origin
                    # Use an actual legal intervening move, preferring castling.
                    waiting = sorted(ready.legal_moves, key=lambda item: (not ready.is_castling(item), ready.is_capture(item), item.uci()))
                    for hold in waiting:
                        if hold.from_square == move.to_square or ready.is_capture(hold) or hold.promotion:
                            continue
                        following = ready.copy()
                        hold_san = following.san(hold)
                        following.push(hold)
                        arrival = chess.Move(attacker_origin, landing)
                        if arrival not in following.legal_moves or following.is_capture(arrival):
                            continue
                        trial = following.copy()
                        trial.push(arrival)
                        if chess.Move(move.to_square, landing) not in trial.legal_moves:
                            continue
                        useful = [square for square in attacks(trial, landing)
                                  if trial.piece_at(square) and trial.piece_at(square).color == pawn.color
                                  and chess.KNIGHT <= trial.piece_at(square).piece_type <= chess.QUEEN
                                  and after.piece_at(square) == trial.piece_at(square) and hold.to_square != square]
                        if not useful:
                            continue
                        paths.append((following, arrival, [prep_san, hold_san], True))
                        break
            for ready, arrival, prefix, future in paths:
                attacked = ready.copy()
                arrival_san = attacked.san(arrival)
                attacked.push(arrival)
                capture = chess.Move(move.to_square, landing)
                if capture not in attacked.legal_moves:
                    continue
                targets = [square for square in attacks(attacked, landing)
                           if attacked.piece_at(square) and attacked.piece_at(square).color == pawn.color
                           and chess.KNIGHT <= attacked.piece_at(square).piece_type <= chess.QUEEN
                           and after.piece_at(square) == attacked.piece_at(square)
                           # A same-piece trade already available to the target
                           # is not a useful pawn-prevention lesson.
                           and not (attacked.piece_at(square).piece_type == piece.piece_type
                                    and chess.Move(square, landing) in attacked.legal_moves)]
                if not targets:
                    continue
                target = max(targets, key=lambda square: attacked.piece_at(square).piece_type)
                # The demonstration must not manufacture the target by moving it
                # onto a newly attacked square while the opponent prepares.
                if prefix:
                    hold = ready.move_stack[-1]
                    if hold.to_square == target:
                        continue
                recapture_san = attacked.san(capture)
                text = f"Guards {chess.square_name(landing)} against a {'future ' if future else ''}{chess.piece_name(piece.piece_type)} attack on your {short_piece(attacked, target)}."
                line = [before.san(move), *prefix, arrival_san, recapture_san]
                evidence = f"{' '.join(line)} is a legal illustration; replies can vary."
                if future:
                    evidence += f" {prefix[0]} prepares the attacking move."
                candidates.append((future, -attacked.piece_at(target).piece_type,
                                   piece.piece_type != chess.BISHOP, len(line), text,
                                   {'text': text, 'evidence': evidence, 'line': line,
                                    'target': chess.square_name(target), 'landing': chess.square_name(landing),
                                    'arrival_index': len(line) - 2}))
    return sorted(candidates, key=lambda item: item[:-1])[0][-1] if candidates else None


def complete_effect(before, move, short_text=None, reply_info=None):
    """One purpose or consequence in at most two compact sentences."""
    short = short_text or concise_effect(before, move, reply_info)
    after = before.copy()
    after.push(move)
    mover = before.piece_at(move.from_square)
    if after.is_game_over() or move.promotion:
        return {'text': short}
    # Extra detail must never replace a verified mate or capture warning.
    if short.startswith(('Allows ', 'Removes ', 'Offers a ', 'Pins ')) or ' can capture this ' in short:
        return {'text': short}
    if before.is_check() and not after.is_check():
        checkers = list(before.checkers())
        if mover.piece_type == chess.KING:
            if len(checkers) == 1:
                checker = checkers[0]
                piece_name = chess.piece_name(before.piece_at(checker).piece_type)
                if before.is_capture(move) and move.to_square == checker:
                    return {'text': f"Captures the checking {piece_name} on {chess.square_name(checker)}."}
                if before.legal_moves.count() == 1:
                    text = f"Only legal escape from the {piece_name}'s check."
                    capture = chess.Move(move.from_square, checker)
                    defenders = list(before.attackers(not mover.color, checker))
                    if capture in before.pseudo_legal_moves and capture not in before.legal_moves and defenders:
                        guard = max(defenders, key=lambda square: before.piece_at(square).piece_type)
                        text += f" The {short_piece(before, guard)} guards {chess.square_name(checker)}, preventing your king from capturing there."
                    return {'text': text}
                return {'text': f"Moves your king out of the {piece_name}'s check."}
            return {'text': 'Moves your king out of double check.'}
        if len(checkers) == 1 and move.to_square in chess.SquareSet(chess.between(checkers[0], before.king(mover.color))):
            return {'text': f"Blocks the {chess.piece_name(before.piece_at(checkers[0]).piece_type)}'s check with your {chess.piece_name(mover.piece_type)} on {chess.square_name(move.to_square)}."}
    if before.is_castling(move):
        rank = chess.square_rank(move.to_square)
        king_file = chess.square_file(move.to_square)
        files = range(max(0, king_file - 1), min(8, king_file + 2))
        shield = [chess.square(file, rank + (1 if mover.color else -1)) for file in files]
        shield = [square for square in shield if after.piece_at(square) == chess.Piece(chess.PAWN, mover.color)]
        return {'text': 'Castles to shelter your king behind its pawns.' if shield
                else 'Castles away from the centre, but your king still lacks pawn cover.'}
    if before.is_capture(move):
        structure = pawn_exchange_structure(before, move, reply_info)
        if structure:
            return {'text': structure}
        if after.is_check():
            return {'text': short}
        return {'text': capture_purpose(before, move, after, reply_info)}
    # Keep the forcing check visible instead of replacing it with a secondary
    # defence or a hypothetical capture after the opponent's reply.
    if after.is_check():
        return {'text': concise_effect(before, move, reply_info)}
    forcing_pawn_attack = mover.piece_type == chess.PAWN and any(
        after.piece_at(square) and after.piece_at(square).color != mover.color
        and chess.KNIGHT <= after.piece_at(square).piece_type <= chess.QUEEN
        for square in attacks(after, move.to_square))
    promotion = promotion_purpose(before, move) if not forcing_pawn_attack else None
    if promotion:
        return {'text': promotion}
    flight = king_flight(before, move)
    if flight:
        return {'text': flight['text']}
    pawn_defense = moved_pawn_defense(before, move, after)
    if pawn_defense:
        return {'text': pawn_defense}
    if mover.piece_type == chess.PAWN and chess.square_file(move.from_square) in (1, 6) and abs(move.to_square - move.from_square) == 8:
        rank = 0 if mover.color else 7
        bishop_file = 2 if chess.square_file(move.from_square) == 1 else 5
        bishop_origin = chess.square(bishop_file, rank)
        if after.piece_at(bishop_origin) == chess.Piece(chess.BISHOP, mover.color):
            future = after.copy()
            future.turn = mover.color
            develop = chess.Move(bishop_origin, move.from_square)
            if develop in future.legal_moves:
                endpoint = chess.square(7 if bishop_file == 2 else 0, 7 if mover.color else 0)
                blockers = list(chess.SquareSet(chess.between(move.from_square, endpoint) & after.occupied))
                text = f"Clears {chess.square_name(move.from_square)} for {move_label(future, future.san(develop))}"
                if blockers:
                    blocker = min(blockers, key=lambda square: abs(chess.square_rank(square) - chess.square_rank(move.from_square)))
                    if after.piece_at(blocker).color == mover.color:
                        text += f"; your {short_piece(after, blocker)} currently limits that bishop's reach on the long diagonal."
                    else:
                        text += f", aiming along the long diagonal at the opponent's {short_piece(after, blocker)}."
                else:
                    text += ', bringing the bishop onto the long diagonal toward the centre.'
                return {'text': text}
    # Flank pawn moves commonly deny entry squares. For central pawns, preserve
    # the more important space or capture purpose rather than invent a remote plan.
    plan = prevention_purpose(before, move) if mover.piece_type == chess.PAWN and chess.square_file(move.from_square) in (0, 1, 6, 7) else None
    if plan:
        return plan
    defense = useful_defense(before, after, move)
    if defense:
        return {'text': defense}
    targets = [square for square in attacks(after, move.to_square)
               if after.piece_at(square) and after.piece_at(square).color != mover.color
               and after.piece_at(square).piece_type != chess.KING]
    if targets:
        target = max(targets, key=lambda square: after.piece_at(square).piece_type)
        future = after.copy()
        future.turn = mover.color
        promotion = chess.QUEEN if mover.piece_type == chess.PAWN and chess.square_rank(target) in (0, 7) else None
        capture = chess.Move(move.to_square, target, promotion=promotion)
        if capture in future.legal_moves:
            future.push(capture)
            recaptures = sorted((reply for reply in future.legal_moves if reply.to_square == target and future.is_capture(reply)),
                                key=lambda reply: (future.piece_at(reply.from_square).piece_type, reply.uci()))
            if recaptures:
                if mover.piece_type == chess.PAWN and after.piece_at(target).piece_type > chess.PAWN:
                    block = exposed_line(after, move.to_square)
                    if block and block['attacker'] == target and block['target'] != after.king(mover.color):
                        return {'text': f"Chases the {short_piece(after, target)} while blocking its attack on your {short_piece(after, block['target'])}."}
                    return {'text': f"Chases the {short_piece(after, target)} with your {chess.square_name(move.from_square)[0]}-pawn."}
                return {'text': f"Attacks the {short_piece(after, target)}."}
            return {'text': f"Attacks the queen on {chess.square_name(target)}." if after.piece_at(target).piece_type == chess.QUEEN
                    else f"Threatens to win the unprotected {short_piece(after, target)}."}
        return {'text': short}
    escape = escape_attack(before, move, after)
    if escape:
        return {'text': escape}
    for change in defense_changes(before, after, mover.color):
        if not change['gained'] or not change['attackers']:
            continue
        target = change['square']
        attacker = max(change['attackers'], key=lambda square: after.piece_at(square).piece_type)
        return {'text': f"Adds a defender to your {short_piece(after, target)} against the opponent's {short_piece(after, attacker)}."}
    if mover.piece_type == chess.PAWN:
        controls = sorted(attacks(after, move.to_square))
        if controls:
            if move.to_square in (chess.D4, chess.E4, chess.D5, chess.E5):
                return {'text': f"Claims central space on {chess.square_name(move.to_square)} and controls {joined(chess.square_name(square) for square in controls)}."}
            return {'text': short}
    if mover.piece_type in (chess.KNIGHT, chess.BISHOP):
        # Name useful central destinations, rather than give an arbitrary control list.
        centre = [square for square in (chess.D4, chess.E4, chess.D5, chess.E5)
                  if square in attacks(after, move.to_square)]
        if centre:
            friendly_pawns = [square for square in centre if after.piece_at(square) == chess.Piece(chess.PAWN, mover.color)]
            if friendly_pawns:
                return {'text': f"Defends your central pawn on {chess.square_name(friendly_pawns[0])} with the {chess.piece_name(mover.piece_type)} on {chess.square_name(move.to_square)}."}
            future = after.copy()
            future.turn = mover.color
            advances = [advance for advance in future.legal_moves if advance.to_square in centre
                        and future.piece_at(advance.from_square).piece_type == chess.PAWN and not future.is_capture(advance)]
            if advances:
                advance = sorted(advances, key=lambda candidate: (candidate.to_square != chess.E4 if mover.color else candidate.to_square != chess.E5, candidate.uci()))[0]
                return {'text': f"Supports {future.san(advance)}: a pawn advancing to {chess.square_name(advance.to_square)} would be defended by the {chess.piece_name(mover.piece_type)} on {chess.square_name(move.to_square)}."}
            return {'text': f"Moves the {chess.piece_name(mover.piece_type)} to {chess.square_name(move.to_square)}, controlling {joined(chess.square_name(square) for square in centre)} to contest the centre."}
    if mover.piece_type == chess.ROOK and 'file' in short:
        file = chess.square_file(move.to_square)
        blockers = [square for square in after.piece_map() if square != move.to_square and chess.square_file(square) == file]
        if blockers:
            nearest = min(blockers, key=lambda square: abs(chess.square_rank(square) - chess.square_rank(move.to_square)))
            if after.piece_at(nearest) == chess.Piece(chess.ROOK, mover.color):
                return {'text': f"Supports your rook on {chess.square_name(nearest)} along the {chess.square_name(move.to_square)[0]}-file."}
            return {'text': f"{short} The {short_piece(after, nearest)} currently limits its reach along that file."}
        return {'text': short}
    return {'text': short}


def add_complete_explanations(before, move, best_info, reply_info, explanation):
    """Keep short and complete forms together so the setting switches instantly."""
    evidence = []
    teaching = explanation.get('teaching', {})
    from .teaching import legal_line
    best_line = legal_line(before, best_info)
    best_reply = {'move_uci': best_line[1]['move'].uci(), 'pv_san': [step['san'] for step in best_line[1:]]} if len(best_line) > 1 else None
    has_cause = bool(teaching.get('theme') and teaching['theme'] not in ('Compare plans', 'Compare useful jobs', 'Create pressure'))
    for field, candidate, info in [('why_played', move, reply_info),
                                  ('why_best', None, None)]:
        if field == 'why_best':
            try:
                candidate = chess.Move.from_uci((best_info or {}).get('move_uci', ''))
            except (ValueError, TypeError):
                candidate = None
            info = best_reply
        if not candidate or candidate not in before.legal_moves:
            explanation[f'complete_{field}'] = explanation[field]
            continue
        # Preserve verified comparisons and their causal context. Complete mode
        # fills gaps in bare move effects rather than padding an adequate reason.
        result = complete_effect(before, candidate, explanation[field], info)
        if teaching.get('comparison_only') or teaching.get('theme') == 'Create pressure':
            result = {'text': explanation[field]}
        elif has_cause and field == 'why_best' and result.get('line'):
            if teaching['theme'] == 'Prevent the opponent’s plan':
                pass
            else:
                result = {'text': explanation[field]}
        elif has_cause or (field == 'why_best' and teaching.get('best_contingency')) or explanation[field].startswith(('Engine reply:', 'The engine line', 'In the engine line')):
            result = {'text': explanation[field]}
        explanation[f'complete_{field}'] = result['text']
        if result.get('line'):
            replay = before.copy()
            proof_steps = []
            for san in result['line']:
                proof_move = replay.parse_san(san)
                proof_steps.append({'san': san, 'text': concise_effect(replay, proof_move),
                                    'complete_text': complete_effect(replay, proof_move)['text']})
                replay.push(proof_move)
            evidence.append({'label': f"{before.san(candidate)} idea", 'text': result['evidence'], 'line': result['line'], 'steps': proof_steps,
                             'target': result['target'], 'landing': result['landing'], 'arrival_index': result['arrival_index']})
    explanation['complete_evidence'] = evidence
    after = before.copy()
    after.push(move)
    for origin, steps, info in [(before, explanation.get('best_steps', []), best_info),
                                (after, explanation.get('refutation_steps', []), reply_info)]:
        replay = origin.copy()
        full_line = legal_line(origin, info)
        for index, step in enumerate(steps):
            step_move = replay.parse_san(step['san'])
            next_info = {'move_uci': full_line[index + 1]['move'].uci()} if index + 1 < len(full_line) else None
            step['complete_text'] = complete_effect(replay, step_move, step['text'], next_info)['text']
            replay.push(step_move)
    return explanation
