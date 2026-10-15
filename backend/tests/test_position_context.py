"""Opening, recapture and practice decisions must use the actual legal position."""
import unittest
from unittest.mock import Mock, patch

import chess
from fastapi import HTTPException

from backend.engine import book, tactics
from backend.engine.evaluator import StockfishEvaluator
from backend.services.analyzer import GameAnalyzer


class FixtureEvaluator:
    def evaluate_position(self, board, **options):
        return StockfishEvaluator._heuristic_fallback(self, board)


def api_module():
    with patch.object(StockfishEvaluator, '_init_engine'):
        from backend import main
    return main


class BookPositionTests(unittest.TestCase):
    def test_endgame_san_does_not_inherit_an_unrelated_opening(self):
        board = chess.Board('7k/8/8/8/8/8/4P3/7K w - - 0 42')
        board.push_san('e4')
        self.assertIsNone(book.check_book_move(['e4'], board))
        self.assertEqual(book.get_game_opening(['e4'], board)['name'], 'Custom / Unnamed Opening')

    def test_standard_book_and_legacy_fen_only_lookup_still_work(self):
        board = chess.Board()
        history = ['e4', 'e5', 'Nf3', 'Nc6']
        for san in history:
            board.push_san(san)
        for actual in (board, chess.Board(board.fen())):
            self.assertIsNotNone(book.check_book_move(history, actual))
            self.assertNotEqual(book.get_game_opening(history, actual)['name'], 'Custom / Unnamed Opening')
        self.assertIsNone(book.check_book_move(['d4', 'd5'], chess.Board(board.fen())))

    def test_irrelevant_en_passant_target_does_not_reject_a_legacy_book_move(self):
        board = chess.Board()
        board.push_san('e4')
        without_ghost = chess.Board(board.fen())
        self.assertNotEqual(board.ep_square, without_ghost.ep_square)
        self.assertIsNotNone(book.check_book_move(['e4'], without_ghost))


class PositionContextTests(unittest.TestCase):
    def test_live_recapture_restores_history_for_standard_and_custom_games(self):
        api = api_module()
        cases = [(chess.STARTING_FEN, ['e4', 'd5', 'exd5'], 'd8d5'),
                 ('7k/8/4p3/3p4/2P5/8/8/7K w - - 0 1', ['cxd5'], 'e6d5')]
        for start, history, uci in cases:
            board = chess.Board(start)
            for san in history:
                board.push_san(san)
            with patch.object(api, 'evaluator', FixtureEvaluator()), patch.object(tactics, 'is_recapture', wraps=tactics.is_recapture) as recapture:
                result = api.evaluate_move_endpoint(api.EvaluateMoveRequest(start_fen=start, fen_before=board.fen(), history_san=history, move_uci=uci))
            before, move = recapture.call_args.args
            self.assertEqual(len(before.move_stack), len(history))
            self.assertTrue(tactics.is_recapture(before, move))
            self.assertTrue(result['is_legal'])

    def test_mismatching_history_preserves_legacy_fen_only_evaluation(self):
        api = api_module()
        board = chess.Board()
        board.push_san('e4')
        for history in (None, ['d4']):
            with patch.object(api, 'evaluator', FixtureEvaluator()), patch.object(tactics, 'is_recapture', wraps=tactics.is_recapture) as recapture:
                result = api.evaluate_move_endpoint(api.EvaluateMoveRequest(fen_before=board.fen(), history_san=history, move_uci='e7e5'))
            self.assertEqual(len(recapture.call_args.args[0].move_stack), 0)
            self.assertEqual(result['fen_before'], board.fen())
            self.assertEqual(result['san'], 'e5')

    def test_practice_promotions_accept_the_recommendation_and_explicit_choices(self):
        api = api_module()
        fen = '7k/P7/8/8/8/8/8/7K w - - 0 1'
        for piece in 'qrbn':
            result = api.check_solution_endpoint(api.CheckSolutionRequest(fen=fen, move_uci='a7a8', best_move_uci=f'a7a8{piece}'))
            self.assertTrue(result['is_legal'])
            self.assertTrue(result['is_best'])
            self.assertIn(f'={piece.upper()}', result['san'])
        alternative = api.check_solution_endpoint(api.CheckSolutionRequest(fen=fen, move_uci='a7a8q', best_move_uci='a7a8n'))
        self.assertTrue(alternative['is_legal'])
        self.assertFalse(alternative['is_best'])

    def test_invalid_live_and_practice_positions_are_rejected_before_search(self):
        api = api_module()
        fen = '4k3/8/8/8/8/8/8/3Q4 w - - 0 1'
        evaluator = Mock()
        with patch.object(api, 'evaluator', evaluator):
            with self.assertRaises(HTTPException) as error:
                api.evaluate_move_endpoint(api.EvaluateMoveRequest(fen_before=fen, move_uci='d1h5'))
            self.assertEqual(error.exception.status_code, 400)
            with self.assertRaises(HTTPException):
                api.check_solution_endpoint(api.CheckSolutionRequest(fen=fen, move_uci='d1h5', best_move_uci='d1h5'))
        evaluator.evaluate_position.assert_not_called()


class PgnPositionTests(unittest.IsolatedAsyncioTestCase):
    async def test_invalid_starting_position_cannot_reach_the_engine(self):
        evaluator = Mock()
        with self.assertRaisesRegex(ValueError, 'Invalid starting position'):
            await GameAnalyzer(evaluator).analyze_game('[FEN "4k3/8/8/8/8/8/8/3Q4 w - - 0 1"]\n\n1. Qh5 *')
        evaluator.evaluate_position.assert_not_called()

    async def test_custom_endgame_is_analysed_instead_of_receiving_book_credit(self):
        evaluator = Mock(wraps=FixtureEvaluator())
        pgn = '[SetUp "1"]\n[FEN "7k/8/8/8/8/8/4P3/7K w - - 0 42"]\n\n42. e4 *'
        result = await GameAnalyzer(evaluator).analyze_game(pgn)
        self.assertGreater(evaluator.evaluate_position.call_count, 0)
        self.assertNotEqual(result['positions'][0]['classification']['classification'], 'book')
        self.assertEqual(result['opening']['name'], 'Custom / Unnamed Opening')


if __name__ == '__main__':
    unittest.main()
