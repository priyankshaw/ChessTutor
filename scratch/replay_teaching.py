"""Inspect coaching against saved real Stockfish evaluations without rerunning search."""
import json
from pathlib import Path
import chess
from backend.engine.explainer import generate_heuristic_explanation

data = json.loads(Path('scratch/teaching_verified.json').read_text(encoding='utf-8'))
for position in data['positions']:
    before = chess.Board(position['fen_before'])
    move = chess.Move.from_uci(position['uci'])
    after = before.copy()
    after.push(move)
    stored_best = position['best_move']
    best = {'move_uci': stored_best['uci'], 'move_san': stored_best['san'], 'pv_san': stored_best['pv_san']}
    steps = position['explanation'].get('refutation_steps') or []
    reply = {'move_uci': steps[0]['uci'], 'pv_san': [step['san'] for step in steps]} if steps else None
    explanation = generate_heuristic_explanation(before, after, move, best, {'best_move': reply}, position['classification']['classification'])
    position['explanation'] = explanation
    if position['classification']['classification'] in ('inaccuracy', 'mistake', 'miss', 'blunder') or position['ply'] == 15:
        print(f"{position['move_number']}.{position['san']}: {explanation['teaching']['theme']}")
        print(explanation['why_played'])
        print(explanation['why_best'])
Path('scratch/teaching_preview.json').write_text(json.dumps(data), encoding='utf-8')
