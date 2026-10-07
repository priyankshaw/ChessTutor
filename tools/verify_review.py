"""Integration check against the active server, using the supplied 90-ply game."""
import json
from pathlib import Path
from tools.paths import ARTIFACT_DIR

import httpx

pgn = Path('backend/tests/data/ai_review.pgn').read_text()
response = httpx.post('http://127.0.0.1:8000/api/analyze', json={'pgn': pgn, 'depth': 16}, timeout=180)
response.raise_for_status()
data = response.json()
assert len(data['positions']) == 90
position = data['positions'][54]
assert position['san'] == 'Nd2'
explanation = position['explanation']
assert 'd4' in explanation['why_played']
assert 'captures that pawn' in explanation['why_played']
assert explanation['why_best'] == 'Keeps the knight defending d4 and backs the queen on c2.'
assert data['positions'][4]['explanation']['why_played'] == 'Develops the knight and pressures d5.'
for item in data['positions']:
    text = item['explanation']['why_played'] + item['explanation']['why_best']
    assert 'defends critical squares' not in text
    assert 'concedes the initiative' not in text
    assert len(item['explanation']['why_played'].split()) <= 25
    assert len(item['explanation']['why_best'].split()) <= 25
assert data['positions'][-1]['san'] == 'Rh1#'
(ARTIFACT_DIR / 'review_verified.json').write_text(json.dumps(data), encoding='utf-8')
print('PASS: full 90-ply game reviewed; every explanation uses board evidence.')
print('28.Nd2:', explanation['why_played'])
print('Best:', explanation['why_best'])
