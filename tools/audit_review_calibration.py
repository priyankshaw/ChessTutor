"""Audit six public games with the current engine, ratings and learner feedback."""
import argparse
import asyncio
import io
import json

import chess.pgn
import httpx

from backend.engine.evaluator import StockfishEvaluator
from backend.services.analyzer import GameAnalyzer
from tools.audit_learner_games import audit, refresh_explanations
from tools.paths import ARTIFACT_DIR


async def run(refresh, fetch_profile=False):
    if fetch_profile:
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.get('http://127.0.0.1:8000/api/games/chesscom/PriyankShaw8', params={'limit': 6})
        response.raise_for_status()
        (ARTIFACT_DIR / 'learner_profile_audit.json').write_text(json.dumps(response.json()), encoding='utf-8')
    profile = json.loads((ARTIFACT_DIR / 'learner_profile_audit.json').read_text(encoding='utf-8'))['games']
    assert len(profile) == 6
    evaluator = None if refresh else StockfishEvaluator()
    if evaluator and not evaluator.engine:
        raise RuntimeError('Native Stockfish required.')
    report = ['# Six-game review calibration audit', '',
              'Six public PriyankShaw8 games fetched through the Chess.com importer. Every move replayed; legal evidence, severity and brief comparisons checked.', '']
    failures = []
    total = 0
    try:
        for metadata in profile:
            game = chess.pgn.read_game(io.StringIO(metadata['pgn']))
            output = ARTIFACT_DIR / f"calibration_{metadata['id']}.json"
            if refresh:
                data = json.loads(output.read_text(encoding='utf-8'))
                refresh_explanations(game, data)
            else:
                data = await GameAnalyzer(evaluator).analyze_game(metadata['pgn'], depth=16)
            output.write_text(json.dumps(data), encoding='utf-8')
            report.extend([f"## [{metadata['white']} vs {metadata['black']}]({metadata['url']})", ''])
            try:
                count = audit(game, data, report)
                total += count
                print(f"PASS: {metadata['id']}, all {count} plies.", flush=True)
            except AssertionError as exc:
                failures.append(f"{metadata['id']}: {exc}")
                print(f"CHECK: {metadata['id']}: {exc}", flush=True)
            report.append('')
            (ARTIFACT_DIR / 'review_calibration_audit.md').write_text('\n'.join(report) + '\n', encoding='utf-8')
        if failures:
            raise AssertionError('\n'.join(failures))
        print(f'PASS: six games, {total} plies.', flush=True)
    finally:
        if evaluator:
            evaluator.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--refresh', action='store_true', help='Rebuild explanations from the saved engine reviews.')
    parser.add_argument('--fetch-profile', action='store_true', help='Fetch six public PriyankShaw8 games through the running importer.')
    args = parser.parse_args()
    asyncio.run(run(args.refresh, args.fetch_profile))
