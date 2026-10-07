"""Audit two public Chess.com games fetched by ChessTutor's profile importer."""
import io
import json
from pathlib import Path
from tools.paths import ARTIFACT_DIR

import chess
import chess.pgn
import httpx

from backend.engine.move_evidence import attacks

games = json.loads((ARTIFACT_DIR / 'profile_audit_selection.json').read_text(encoding='utf-8'))
report = ['# PriyankShaw8 public-game explanation audit', '',
          'Source: Chess.com public API, through the existing ChessTutor profile importer. Both games analyzed with native Stockfish at depth 16.', '',
          'Every ply replayed from its legal starting position. Short/complete summaries, legal continuations, illustrative plans, and evaluation-based severity checked.', '']
total = 0
for game_index, metadata in enumerate(games, 1):
    game = chess.pgn.read_game(io.StringIO(metadata['pgn']))
    moves = list(game.mainline_moves())
    response = httpx.post('http://127.0.0.1:8000/api/analyze', json={'pgn': metadata['pgn'], 'depth': 16}, timeout=300)
    response.raise_for_status()
    data = response.json()
    assert len(data['positions']) == len(moves)
    board = game.board()
    report.extend([f"## [{metadata['white']} vs {metadata['black']}]({metadata['url']})", '',
                   '| Move | Rating | Played effect | Best alternative |', '| --- | --- | --- | --- |'])
    for move, position in zip(moves, data['positions']):
        assert position['fen_before'] == board.fen()
        assert position['san'] == board.san(move)
        before = board.copy()
        board.push(move)
        assert position['fen_after'] == board.fen()
        explanation = position['explanation']
        rating = position['classification']
        assert (position['color'] == 'white') == before.turn
        for field in ('why_played', 'why_best'):
            assert len(explanation[field].split()) <= 30, (position['san'], explanation[field])
            assert len(explanation[f'complete_{field}'].split()) <= 40
            assert 'Engine reply:' not in explanation[field]
        if rating['classification'] == 'forced':
            assert before.legal_moves.count() == 1
        if rating['classification'] == 'blunder':
            assert rating['cp_loss'] >= 250 or rating['win_loss'] >= 20 or (
                position['eval']['best_win_percent'] >= 68 and position['eval']['win_percent'] <= 42)
        for origin, steps in ((before, explanation['best_steps']), (board, explanation['refutation_steps'])):
            replay = origin.copy()
            for step in steps:
                assert len(step['complete_text'].split()) <= 40
                replay.push_san(step['san'])
        for field in ('played_line', 'comparison_line'):
            replay = before.copy()
            for san in explanation['teaching'].get(field, []):
                replay.push_san(san)
        for idea in explanation['complete_evidence']:
            replay = before.copy()
            for index, san in enumerate(idea['line']):
                assert idea['steps'][index]['san'] == san
                replay.push_san(san)
                if index == idea['arrival_index']:
                    assert chess.parse_square(idea['target']) in attacks(replay, chess.parse_square(idea['landing']))
            assert replay.piece_at(chess.parse_square(idea['landing'])) == chess.Piece(chess.PAWN, before.turn)
        if explanation['teaching']['theme'] == 'Piece safety':
            reply = board.parse_san(explanation['refutation_steps'][0]['san'])
            replay = board.copy()
            replay.push(reply)
            assert not any(candidate.to_square == reply.to_square and replay.is_capture(candidate) for candidate in replay.legal_moves)
        label = f"{position['move_number']}{'.' if position['color'] == 'white' else '...'}{position['san']}"
        report.append(f"| {label} | {rating['name']} | {explanation['complete_why_played']} | {position['best_move']['san']}: {explanation['complete_why_best']} |")
    (ARTIFACT_DIR / f'profile_game_{game_index}_verified.json').write_text(json.dumps(data), encoding='utf-8')
    if game_index == 1:
        fork = data['positions'][20]['explanation']
        assert 'forks the queen on d8 and rook on f8' in fork['complete_why_played']
        assert 'Trades your bishop' not in fork['complete_why_played']
        assert data['positions'][17]['explanation']['teaching']['theme'] == 'Avoid the fork'
    else:
        promotion_capture = data['positions'][24]['explanation']
        assert 'promoted queen on a1' in promotion_capture['complete_why_played']
        assert 'gaining material' not in promotion_capture['complete_why_played']
        assert 'rook on e8 attack the queen on e5' in data['positions'][33]['explanation']['complete_why_played']
    report.append('')
    total += len(moves)
    print(f"PASS: {metadata['id']}, {len(moves)} plies", flush=True)
(ARTIFACT_DIR / 'profile_explanation_audit.md').write_text('\n'.join(report) + '\n', encoding='utf-8')
print(f'PASS: two additional games, all {total} plies, legal board states/lines, concise explanations, and evaluation-based severity.')
