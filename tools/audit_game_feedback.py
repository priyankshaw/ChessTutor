"""Audit any supplied PGN with Stockfish, or reuse its verified engine response."""
import argparse
import asyncio
import json
from pathlib import Path

import chess.pgn

from backend.engine.evaluator import StockfishEvaluator
from backend.services.analyzer import GameAnalyzer
from tools.audit_learner_games import audit, refresh_explanations
from tools.paths import ARTIFACT_DIR


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pgn', type=Path)
    parser.add_argument('--engine-cache', type=Path)
    parser.add_argument('--output', default='supplied_game_feedback')
    args = parser.parse_args()
    with args.pgn.open(encoding='utf-8') as source:
        game = chess.pgn.read_game(source)
    if not game or game.errors:
        raise ValueError('A valid complete PGN is required.')
    if args.engine_cache:
        data = json.loads(args.engine_cache.read_text(encoding='utf-8'))
        moves = list(game.mainline_moves())
        if len(data['positions']) != len(moves):
            raise ValueError('Engine cache does not match this game.')
        board = game.board()
        for move, position in zip(moves, data['positions']):
            if position['fen_before'] != board.fen() or position['san'] != board.san(move):
                raise ValueError('Engine cache does not match this game.')
            board.push(move)
        refresh_explanations(game, data)
    else:
        evaluator = StockfishEvaluator()
        try:
            if not evaluator.engine:
                raise RuntimeError('Native Stockfish is required for this audit.')
            print('Stockfish analysis started.', flush=True)
            data = asyncio.run(GameAnalyzer(evaluator).analyze_game(args.pgn.read_text(encoding='utf-8'), depth=16))
        finally:
            evaluator.close()
    # Preserve the response even when a check flags feedback that needs repair.
    (ARTIFACT_DIR / f'{args.output}.json').write_text(json.dumps(data), encoding='utf-8')
    report = [f"# {game.headers.get('White')} vs {game.headers.get('Black')} feedback audit", '',
              'All moves replayed; short and complete explanations, engine lines, and illustrative plans checked.', '']
    total = audit(game, data, report)
    report.extend(['', '| Move | Short explanation | Short alternative |', '| --- | --- | --- |'])
    for position in data['positions']:
        label = f"{position['move_number']}{'.' if position['color'] == 'white' else '...'}{position['san']}"
        explanation = position['explanation']
        report.append(f"| {label} | {explanation['why_played']} | {position['best_move']['san']}: {explanation['why_best']} |")
    (ARTIFACT_DIR / f'{args.output}.md').write_text('\n'.join(report) + '\n', encoding='utf-8')
    print(f'PASS: all {total} plies, legal board states and feedback lines.', flush=True)


if __name__ == '__main__':
    main()
