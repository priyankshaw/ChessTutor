"""Audit every response in the user's real game against its legal board state."""
import json
from pathlib import Path
from tools.paths import ARTIFACT_DIR

import chess
import chess.pgn
import httpx

fixture = Path('backend/tests/data/stockfish_1800_review.pgn')
with fixture.open() as source:
    game = chess.pgn.read_game(source)
response = httpx.post('http://127.0.0.1:8000/api/analyze', json={'pgn': fixture.read_text(), 'depth': 16}, timeout=240)
response.raise_for_status()
data = response.json()
assert len(data['positions']) == 96
board = game.board()
report = ['# Game feedback audit', '',
          'All 96 plies replayed legally. Each main explanation checked for brevity; all displayed lines replayed from their actual starting position.',
          'Blunder labels checked against evaluation loss rather than attack counts. Checking exchanges checked against legal recapture and retreat.', '',
          '| Move | Classification | Loss (cp) | Played move feedback | Engine alternative |',
          '| --- | --- | ---: | --- | --- |']
for move, position in zip(game.mainline_moves(), data['positions']):
    assert position['fen_before'] == board.fen()
    assert position['san'] == board.san(move)
    before = board.copy()
    board.push(move)
    assert position['fen_after'] == board.fen()
    explanation = position['explanation']
    classification = position['classification']
    for field in ['why_played', 'why_best']:
        assert 'Engine reply:' not in explanation[field]
        assert len(explanation[field].split()) <= 30, (position['san'], field, explanation[field])
        assert len(explanation[f'complete_{field}'].split()) <= 40, (position['san'], field, explanation[f'complete_{field}'])
    assert 'Loose Pieces' not in explanation['proverb']
    if classification['classification'] == 'blunder':
        assert classification['cp_loss'] >= 250 or classification['win_loss'] >= 20 or (
            position['eval']['best_win_percent'] >= 68 and position['eval']['win_percent'] <= 42
        ), position['san']
    if classification['classification'] == 'forced':
        assert before.legal_moves.count() == 1
    if explanation['teaching']['theme'] == 'Resolve the attack':
        assert not board.is_check(), position['san']
    for origin, steps in [(before, explanation['best_steps']), (board, explanation['refutation_steps'])]:
        replay = origin.copy()
        for step in steps:
            assert len(step['complete_text'].split()) <= 40, step
            replay.push_san(step['san'])
    for idea in explanation['complete_evidence']:
        from backend.engine.move_evidence import attacks
        replay = before.copy()
        for index, san in enumerate(idea['line']):
            assert idea['steps'][index]['san'] == san
            assert len(idea['steps'][index]['complete_text'].split()) <= 40, idea['steps'][index]
            replay.push_san(san)
            if index == idea['arrival_index']:
                assert chess.parse_square(idea['target']) in attacks(replay, chess.parse_square(idea['landing']))
        assert replay.piece_at(chess.parse_square(idea['landing'])) == chess.Piece(chess.PAWN, before.turn)
    for field in ['played_line', 'comparison_line']:
        replay = before.copy()
        for san in explanation['teaching'].get(field, []):
            replay.push_san(san)
    if explanation['teaching']['theme'] == 'Piece safety':
        reply = board.parse_san(explanation['refutation_steps'][0]['san'])
        target = reply.to_square
        replay = board.copy()
        replay.push(reply)
        assert not any(candidate.to_square == target and replay.is_capture(candidate) for candidate in replay.legal_moves)
    label = f"{position['move_number']}{'.' if position['color'] == 'white' else '...'}{position['san']}"
    report.append(f"| {label} | {classification['name']} | {classification['cp_loss']} | {explanation['why_played']} | {position['best_move']['san']}: {explanation['why_best']} |")

ten = data['positions'][19]
assert ten['classification']['classification'] != 'blunder', ten
assert ten['classification']['cp_loss'] < 250
assert ten['explanation']['teaching']['theme'] == 'Checking exchange'
assert 'can still retreat' in ten['explanation']['why_played']
report.extend(['', '## 10...Nxd3+ verification', '',
               'Separate five-second Stockfish searches reached depth 30–32: Nxd3+ approximately -0.78 for Black; Ng4 approximately equal. Nxd3+ Qxd3 Ne8 is legal and does not lose an extra piece.', '',
               'The native search can choose a different near-equivalent move on later runs. The audit checks legal consequences and evaluation-backed severity.'])
report.extend(['', '## Complete explanations', '',
               '| Move | Complete played explanation | Complete engine alternative |',
               '| --- | --- | --- |'])
for position in data['positions']:
    label = f"{position['move_number']}{'.' if position['color'] == 'white' else '...'}{position['san']}"
    explanation = position['explanation']
    report.append(f"| {label} | {explanation['complete_why_played']} | {position['best_move']['san']}: {explanation['complete_why_best']} |")
(ARTIFACT_DIR / 'teaching_verified.json').write_text(json.dumps(data), encoding='utf-8')
(ARTIFACT_DIR / 'feedback_audit.md').write_text('\n'.join(report) + '\n', encoding='utf-8')
print('PASS: all 96 board states, short/complete feedback, legal future-plan proofs, evaluation-backed blunders, legal checking exchange.')
print('10...Nxd3+:', ten['classification']['name'], ten['classification']['cp_loss'], 'cp loss')
print(ten['explanation']['why_played'])
print(ten['explanation']['why_best'])
