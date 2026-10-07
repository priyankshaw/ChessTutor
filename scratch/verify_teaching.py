import json
from pathlib import Path
import httpx

pgn = Path('backend/tests/data/stockfish_1800_review.pgn').read_text(encoding='utf-8')
response = httpx.post('http://127.0.0.1:8000/api/analyze', json={'pgn': pgn, 'depth': 16}, timeout=240)
response.raise_for_status()
data = response.json()
assert len(data['positions']) == 96
six = data['positions'][10]
assert six['san'] == 'a4'
assert six['explanation']['teaching']['theme'] == 'Pawn weaknesses'
assert 'b4' in six['explanation']['why_played'] and 'a3' in six['explanation']['why_played']
assert 'b4' in six['explanation']['why_best']
for position in data['positions']:
    explanation = position['explanation']
    assert len(explanation['why_played'].split()) <= 30, (position['san'], explanation['why_played'])
    assert len(explanation['why_best'].split()) <= 30, (position['san'], explanation['why_best'])
    assert 'critical squares' not in explanation['why_played'] + explanation['why_best']
    line = explanation['teaching'].get('comparison_line')
    if line:
        import chess
        board = chess.Board(position['fen_before'])
        for san in line:
            board.push_san(san)
Path('scratch/teaching_verified.json').write_text(json.dumps(data), encoding='utf-8')
for index in (10, 11, 14, 18, 54, 78, 80, 94):
    position = data['positions'][index]
    print(position['move_number'], position['san'], position['classification']['classification'], position['best_move']['san'])
    print(position['explanation']['why_played'])
    print(position['explanation']['why_best'])
print('PASS: all 96 plies; short causal comparisons, legal proof lines, move-six pawn weakness.')
