"""Ratings compare the same search; mate labels belong to the played move."""
import unittest
from unittest.mock import MagicMock, Mock, patch

import chess

from backend.engine.evaluator import cp_to_win_percent, StockfishEvaluator
from backend.services.analyzer import GameAnalyzer


class ComparisonEvaluator:
    def __init__(self, ranked=True, best_mate=None, reply_mate=None):
        self.ranked = ranked
        self.best_mate = best_mate
        self.reply_mate = reply_mate
        self.calls = 0

    def evaluate_position(self, board, **options):
        self.calls += 1
        root = board.turn
        san = 'Nf3' if root else 'e5'
        mate = self.best_mate if root else self.reply_mate
        cp = (50 if root else 900) if mate is None else 10000
        best = {'move_uci': board.parse_san(san).uci(), 'move_san': san,
                'cp': cp, 'mate': mate, 'win_percent': cp_to_win_percent(cp, mate),
                'pv_san': [san]}
        top = [best]
        if root and self.ranked:
            top.append({'move_uci': board.parse_san('a3').uci(), 'move_san': 'a3',
                        'cp': 40, 'mate': None, 'win_percent': cp_to_win_percent(40, None),
                        'pv_san': ['a3', 'e5']})
        return {'best_move': best, 'top_moves': top, 'eval_cp': cp,
                'eval_mate': mate, 'win_percent': best['win_percent']}


class ReviewCalibrationTests(unittest.IsolatedAsyncioTestCase):
    async def review(self, evaluator):
        with patch('backend.services.analyzer.check_book_move', return_value=None):
            data = await GameAnalyzer(evaluator).analyze_game('1. a3 *')
        self.assertEqual(evaluator.calls, 2 if evaluator.ranked else 3)
        return data['positions'][0]

    async def test_runner_up_uses_its_same_root_score(self):
        position = await self.review(ComparisonEvaluator())
        self.assertEqual(position['classification']['classification'], 'excellent')
        self.assertEqual(position['classification']['cp_loss'], 10)
        self.assertEqual(position['eval']['cp'], 40)
        self.assertEqual(position['eval']['white_cp'], 40)
        self.assertEqual(position['eval']['win_percent'], cp_to_win_percent(40, None))
        self.assertIsNone(position['eval']['mate'])

    async def test_unranked_move_does_not_inherit_the_best_moves_mate(self):
        position = await self.review(ComparisonEvaluator(ranked=False, best_mate=3))
        self.assertIsNone(position['eval']['mate'])
        self.assertIsNone(position['eval']['white_mate'])
        self.assertEqual(position['eval']['cp'], -900)

    async def test_newly_found_forced_mate_overrides_older_finite_rank(self):
        position = await self.review(ComparisonEvaluator(reply_mate=3))
        self.assertEqual(position['eval']['mate'], -3)
        self.assertEqual(position['eval']['white_mate'], -3)
        self.assertEqual(position['eval']['cp'], -10000)
        self.assertEqual(position['classification']['classification'], 'blunder')

    async def test_unranked_move_gets_a_comparison_at_the_same_root_and_requested_depth(self):
        class PairEvaluator(ComparisonEvaluator):
            def evaluate_position(self, board, **options):
                result = super().evaluate_position(board, **options)
                if options.get('root_moves'):
                    self.comparison = (board.fen(), options)
                    played = {'move_uci': 'a2a3', 'move_san': 'a3', 'cp': 45, 'mate': None,
                              'win_percent': cp_to_win_percent(45, None), 'pv_san': ['a3', 'e5']}
                    result['top_moves'].append(played)
                return result

        evaluator = PairEvaluator(ranked=False)
        with patch('backend.services.analyzer.check_book_move', return_value=None):
            data = await GameAnalyzer(evaluator).analyze_game('1. a3 *', depth=20)
        position = data['positions'][0]
        self.assertEqual(position['classification']['classification'], 'excellent')
        self.assertEqual(position['classification']['cp_loss'], 5)
        self.assertEqual(evaluator.comparison[0], position['fen_before'])
        self.assertEqual(evaluator.comparison[1]['depth'], 20)
        self.assertEqual([move.uci() for move in evaluator.comparison[1]['root_moves']], ['g1f3', 'a2a3'])

    async def test_live_variation_uses_the_same_comparison_and_does_not_inherit_mate(self):
        from backend.main import EvaluateMoveRequest, evaluate_move_endpoint
        for evaluator, expected_loss in [(ComparisonEvaluator(), 10),
                                         (ComparisonEvaluator(ranked=False, best_mate=3), 10900)]:
            with patch('backend.main.evaluator', evaluator), patch('backend.engine.book.check_book_move', return_value=None):
                position = evaluate_move_endpoint(EvaluateMoveRequest(fen_before=chess.STARTING_FEN, move_uci='a2a3'))
            self.assertEqual(position['classification']['cp_loss'], expected_loss)
            self.assertIsNone(position['eval']['mate'])
            self.assertIsNone(position['eval']['white_mate'])

    async def test_review_and_live_variation_share_the_players_rating(self):
        from backend.main import EvaluateMoveRequest, evaluate_move_endpoint
        class RatedEvaluator(ComparisonEvaluator):
            def evaluate_position(self, board, **options):
                result = super().evaluate_position(board, **options)
                if board.turn:
                    result['top_moves'][1].update(cp=-130, win_percent=cp_to_win_percent(-130, None))
                return result
        for header, rating, expected in [('422', 422, 'inaccuracy'), ('?', None, 'mistake')]:
            with patch('backend.services.analyzer.check_book_move', return_value=None):
                review = await GameAnalyzer(RatedEvaluator()).analyze_game(f'[WhiteElo "{header}"]\n\n1. a3 *')
            with patch('backend.main.evaluator', RatedEvaluator()), patch('backend.engine.book.check_book_move', return_value=None):
                live = evaluate_move_endpoint(EvaluateMoveRequest(fen_before=chess.STARTING_FEN, move_uci='a2a3', player_elo=rating))
            self.assertEqual(review['positions'][0]['classification']['classification'], expected)
            self.assertEqual(live['classification'], review['positions'][0]['classification'])

    async def test_bad_position_decline_is_mistake_in_review_and_live(self):
        from backend.main import EvaluateMoveRequest, evaluate_move_endpoint

        class LosingEvaluator(ComparisonEvaluator):
            def evaluate_position(self, board, **options):
                result = super().evaluate_position(board, **options)
                if board.turn:
                    for entry, cp in zip(result['top_moves'], (-137, -439)):
                        entry.update(cp=cp, win_percent=cp_to_win_percent(cp, None))
                return result

        for rating in (None, 3096):
            headers = f'[WhiteElo "{rating}"]\n\n' if rating else ''
            with patch('backend.services.analyzer.check_book_move', return_value=None):
                review = await GameAnalyzer(LosingEvaluator()).analyze_game(headers + '1. a3 *')
            with patch('backend.main.evaluator', LosingEvaluator()), patch('backend.engine.book.check_book_move', return_value=None):
                live = evaluate_move_endpoint(EvaluateMoveRequest(
                    fen_before=chess.STARTING_FEN, move_uci='a2a3', player_elo=rating))
            self.assertEqual(live['classification']['classification'], 'mistake')
            self.assertEqual(live['classification'], review['positions'][0]['classification'])


class EvaluatorFailureTests(unittest.TestCase):
    def evaluator(self):
        with patch.object(StockfishEvaluator, '_init_engine'):
            return StockfishEvaluator(stockfish_path='fixture')

    def test_missing_or_failed_engine_does_not_invent_move_quality(self):
        evaluator = self.evaluator()
        evaluator.engine = None
        with patch.object(evaluator, '_init_engine'), self.assertRaisesRegex(RuntimeError, 'unavailable'):
            evaluator.evaluate_position(chess.Board())
        evaluator.engine = Mock()
        evaluator.engine.analysis.side_effect = OSError('engine closed')
        with self.assertRaisesRegex(RuntimeError, 'analysis failed'):
            evaluator.evaluate_position(chess.Board())

    def test_terminal_draws_have_zero_score_without_an_engine(self):
        evaluator = self.evaluator()
        evaluator.engine = None
        for fen in ['7k/5K2/6Q1/8/8/8/8/8 b - - 0 1', '7k/8/8/8/8/8/8/K7 w - - 0 1']:
            result = evaluator.evaluate_position(chess.Board(fen))
            self.assertEqual(result['eval_cp'], 0)
            self.assertEqual(result['win_percent'], 50)
            self.assertIsNone(result['eval_mate'])

    def test_partial_multipv_depth_cannot_change_the_completed_comparison(self):
        evaluator = self.evaluator()
        evaluator.engine = MagicMock()
        board = chess.Board()
        def entry(depth, rank, cp, san, **extra):
            return {'depth': depth, 'multipv': rank, 'score': chess.engine.PovScore(chess.engine.Cp(cp), board.turn),
                    'pv': [board.parse_san(san)], **extra}
        evaluator.engine.analysis.return_value.__enter__.return_value = iter([
            entry(12, 1, 30, 'Nf3'), entry(12, 2, 29, 'd4'), entry(13, 1, 100, 'Nf3'),
            entry(13, 2, 0, 'd4', upperbound=True)])
        result = evaluator.evaluate_position(board)
        self.assertEqual([move['depth'] for move in result['top_moves']], [12, 12])
        self.assertEqual([move['cp'] for move in result['top_moves']], [30, 29])
        self.assertTrue(result['best_move']['is_full_search'])

        evaluator.engine.analysis.return_value.__enter__.return_value = iter([entry(13, 1, 100, 'Nf3')])
        result = evaluator.evaluate_position(board, root_moves=[board.parse_san('Nf3')])
        self.assertEqual(result['best_move']['depth'], 13)
        self.assertFalse(result['best_move']['is_full_search'])

        evaluator.engine.analysis.return_value.__enter__.return_value = iter([entry(13, 1, 100, 'Nf3')])
        with self.assertRaisesRegex(RuntimeError, 'analysis failed'):
            evaluator.evaluate_position(board)


if __name__ == '__main__':
    unittest.main()
