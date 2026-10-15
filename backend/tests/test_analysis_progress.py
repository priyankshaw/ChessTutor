"""Progress must describe finished analysis, including odd and partial PGNs."""
import asyncio
import json
import unittest
from unittest.mock import patch

from backend.engine.evaluator import StockfishEvaluator
from backend.services.analyzer import GameAnalyzer
from backend.services.analysis_stream import stream_analysis


class StaticEvaluator:
    def evaluate_position(self, board, **options):
        # A deterministic legal evaluation; never launches a native engine.
        return StockfishEvaluator._heuristic_fallback(self, board)


class AnalysisProgressTests(unittest.IsolatedAsyncioTestCase):
    async def review(self, pgn):
        events = []

        async def progress(event):
            events.append(event)

        result = await GameAnalyzer(StaticEvaluator()).analyze_game(pgn, on_progress=progress)
        self.assertEqual([event['completed_plies'] for event in events], list(range(len(result['positions']) + 1)))
        return result, events

    async def test_book_moves_report_real_progress_without_engine_search(self):
        with patch.object(StaticEvaluator, 'evaluate_position', side_effect=AssertionError('Book moves do not search')):
            result, events = await self.review('1. d4 d5 2. c4 c6 3. Nc3 Nf6 *')
        self.assertEqual(len(result['positions']), 6)
        self.assertEqual([event['completed_moves'] for event in events], [0, 0, 1, 1, 2, 2, 3])
        self.assertTrue(all(event['total_moves'] == 3 and event['total_plies'] == 6 for event in events))

    async def test_final_white_move_completes_the_last_move(self):
        result, events = await self.review('1. d4 d5 2. c4 *')
        self.assertEqual([event['completed_moves'] for event in events], [0, 0, 1, 2])
        self.assertEqual(events[-1]['total_moves'], 2)
        self.assertEqual(result['total_plies'], 3)

    async def test_game_starting_with_black_counts_partial_move_groups(self):
        pgn = '[SetUp "1"]\n[FEN "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR b KQkq - 0 42"]\n\n42... d5 43. d4 Nf6 *'
        result, events = await self.review(pgn)
        self.assertEqual([event['completed_moves'] for event in events], [0, 1, 1, 2])
        self.assertTrue(all(event['total_moves'] == 2 for event in events))
        self.assertEqual([position['move_number'] for position in result['positions']], [42, 43, 43])

    async def test_progress_does_not_change_the_completed_review(self):
        analyzer = GameAnalyzer(StaticEvaluator())
        pgn = '1. a3 h6 2. e4 e5 3. Nf3 Nc6 *'
        legacy = await analyzer.analyze_game(pgn)
        streamed, _ = await self.review(pgn)
        self.assertEqual(streamed, legacy)

    async def test_empty_game_cannot_be_reported_as_complete(self):
        with self.assertRaisesRegex(ValueError, 'no moves'):
            await self.review('[Event "Empty"]\n\n*')


class StreamTests(unittest.IsolatedAsyncioTestCase):
    async def test_first_progress_arrives_before_analysis_completes(self):
        release = asyncio.Event()

        class Analyzer:
            async def analyze_game(self, on_progress, **options):
                await on_progress({'completed_moves': 0, 'total_moves': 32})
                await release.wait()
                return {'headers': {'White': 'Priyank Shaw'}, 'positions': []}

        stream = stream_analysis(Analyzer())
        first = json.loads(await anext(stream))
        self.assertEqual(first['type'], 'progress')
        self.assertEqual(first['total_moves'], 32)
        self.assertFalse(release.is_set())
        release.set()
        completed = json.loads(await anext(stream))
        self.assertEqual(completed['type'], 'complete')
        self.assertEqual(completed['data']['headers']['White'], 'Priyank Shaw')
        await stream.aclose()

    async def test_disconnect_cancels_the_remaining_game(self):
        cancelled = asyncio.Event()

        class Analyzer:
            async def analyze_game(self, on_progress, **options):
                try:
                    await on_progress({'completed_moves': 0, 'total_moves': 32})
                    await asyncio.Event().wait()
                finally:
                    cancelled.set()

        stream = stream_analysis(Analyzer())
        await anext(stream)
        await stream.aclose()
        self.assertTrue(cancelled.is_set())

    async def test_analysis_failure_emits_error_without_a_completed_review(self):
        class Analyzer:
            async def analyze_game(self, **options):
                raise ValueError('Invalid PGN text.')

        events = [json.loads(line) async for line in stream_analysis(Analyzer())]
        self.assertEqual(events, [{'type': 'error', 'detail': 'Invalid PGN text.'}])

    async def test_slow_reader_does_not_accumulate_unbounded_progress(self):
        sent = []

        class Analyzer:
            async def analyze_game(self, on_progress, **options):
                for completed in range(20):
                    await on_progress({'completed_moves': completed, 'total_moves': 20})
                    sent.append(completed)
                return {'positions': []}

        stream = stream_analysis(Analyzer())
        await anext(stream)
        await asyncio.sleep(0)
        self.assertLessEqual(len(sent), 2)
        await stream.aclose()


if __name__ == '__main__':
    unittest.main()
