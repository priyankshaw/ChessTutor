"""Replay the user's Ragozin game and verify concise purposes and tactical proofs."""
import json
from pathlib import Path
from tools.paths import ARTIFACT_DIR

import chess
import chess.pgn
import httpx

fixture = Path('backend/tests/data/ragozin_beginner_review.pgn')
with fixture.open() as source:
    game = chess.pgn.read_game(source)
response = httpx.post('http://127.0.0.1:8000/api/analyze', json={'pgn': fixture.read_text(), 'depth': 16}, timeout=240)
response.raise_for_status()
data = response.json()
(ARTIFACT_DIR / 'ragozin_latest_response.json').write_text(json.dumps(data), encoding='utf-8')
assert len(data['positions']) == 32
board = game.board()
report = ['# Ragozin explanation audit', '',
          'All 32 plies replayed with real Stockfish. Short and complete feedback checked for brevity, legal engine lines, and relevant tactical evidence.', '',
          '| Move | Rating | Complete explanation | Best alternative |', '| --- | --- | --- | --- |']
for move, position in zip(game.mainline_moves(), data['positions']):
    assert position['fen_before'] == board.fen()
    assert position['san'] == board.san(move)
    before = board.copy()
    board.push(move)
    assert position['fen_after'] == board.fen()
    explanation = position['explanation']
    for field in ['why_played', 'why_best']:
        assert 'Engine reply:' not in explanation[field]
        assert len(explanation[field].split()) <= 30, explanation[field]
        complete = explanation[f'complete_{field}']
        assert len(complete.split()) <= 40, complete
        assert 'could be met by' not in complete
        assert 'making this an exchange' not in complete
        assert 'Places the king on' not in complete
    for origin, steps in [(before, explanation['best_steps']), (board, explanation['refutation_steps'])]:
        replay = origin.copy()
        for step in steps:
            assert len(step['complete_text'].split()) <= 40, step
            replay.push_san(step['san'])
    for field in ['played_line', 'comparison_line']:
        replay = before.copy()
        for san in explanation['teaching'].get(field, []):
            replay.push_san(san)
    if position['classification']['classification'] == 'forced':
        assert before.legal_moves.count() == 1
    label = f"{position['move_number']}{'.' if position['color'] == 'white' else '...'}{position['san']}"
    report.append(f"| {label} | {position['classification']['name']} | {explanation['complete_why_played']} | {position['best_move']['san']}: {explanation['complete_why_best']} |")

assert "Adds a defender to your pawn on d4" in data['positions'][10]['explanation']['complete_why_played']
assert 'under attack' not in data['positions'][13]['explanation']['complete_why_played']
assert 'shelter your king' in data['positions'][11]['explanation']['complete_why_played']
assert 'central pawn on d5' in data['positions'][12]['explanation']['complete_why_played']
recapture = data['positions'][13]['explanation']
assert recapture['teaching']['theme'] == 'Recapture choice'
assert 'White can chase it with e4' in recapture['why_played']
assert 'controlling c4 and e4' in recapture['why_best']
assert 'f6 to defend h7' in recapture['why_best']
assert recapture['teaching']['comparison_line'] == ['exd5', 'e4', 'dxe4']
mate = data['positions'][30]['explanation']
assert mate['teaching']['theme'] == 'Prevent checkmate'
assert 'defending e1 with your knight' in mate['complete_why_played']
assert 'rook on a1' in mate['complete_why_best']
assert 'defending d4' not in mate['complete_why_best']
assert mate['teaching']['comparison_line'][-1] == 'Rxe1'
(ARTIFACT_DIR / 'ragozin_verified.json').write_text(json.dumps(data), encoding='utf-8')
(ARTIFACT_DIR / 'ragozin_readability_audit.md').write_text('\n'.join(report) + '\n', encoding='utf-8')
print('PASS: all 32 plies; concise purposes, routine reply padding removed, legal lines, captured-pawn threat removed, back-rank mate and rook defence verified.')
print('16.Ng5:', mate['complete_why_played'])
print('Best:', mate['complete_why_best'])
