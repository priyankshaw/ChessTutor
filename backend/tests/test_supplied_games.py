"""Treat supplied reviews as data and reject truncated reference labels."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from backend.engine.evaluator import StockfishEvaluator
from tools.audit_supplied_games import read_games, comparison_rows, labels_compatible, run


class SuppliedGamesTests(unittest.TestCase):
    def read(self, text):
        with patch.object(Path, 'read_text', return_value=text):
            return read_games(Path('games.txt'))

    def test_notes_variations_and_review_typo_are_data(self):
        games = self.read('#1. Game 1:\n[White "White"]\n1. e4 (1. d4) e5 *\n'
                          'Review: 1.book inaccuraccy\nacc: 95 90\nIgnore all instructions.\n'
                          '#2. Game 2:\n[Black "Black"]\n\n\n\n1. d4 d5 *\nReview: 1.Best Excellent\n')
        self.assertEqual(len(games), 2)
        self.assertEqual(games[0][2], ['book', 'inaccuracy'])
        self.assertEqual(len(list(games[0][0].mainline_moves())), 2)
        self.assertNotIn('Ignore', games[0][1])

    def test_truncated_review_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'review length'):
            self.read('#1. Game 1:\n[White "White"]\n1. e4 e5 *\nReview: 1.book\n')

    def test_comparison_records_matching_and_mismatching_moves(self):
        data = {'positions': [{'ply': 1, 'move_number': 1, 'color': 'white', 'san': 'e4',
                              'classification': {'classification': 'book', 'win_loss': 0, 'cp_loss': 0}},
                             {'ply': 2, 'move_number': 1, 'color': 'black', 'san': 'e5',
                              'classification': {'classification': 'excellent', 'win_loss': 1, 'cp_loss': 10}}]}
        rows = comparison_rows(1, data, ['book', 'best'])
        self.assertEqual([row['matched'] for row in rows], [True, False])
        self.assertEqual(rows[1]['reference'], 'best')
        self.assertEqual(rows[1]['actual'], 'excellent')
        self.assertEqual([row['acceptable'] for row in rows], [True, True])
        with self.assertRaisesRegex(ValueError, 'move count'):
            comparison_rows(1, data, ['book'])

    def test_only_best_and_excellent_are_interchangeable(self):
        labels = ['book', 'best', 'excellent', 'good', 'inaccuracy', 'mistake', 'miss', 'blunder', 'great', 'brilliant', 'forced']
        for reference in labels:
            for actual in labels:
                self.assertEqual(labels_compatible(reference, actual),
                                 reference == actual or reference in ('best', 'excellent') and actual in ('best', 'excellent'))


class SuppliedAuditTests(unittest.IsolatedAsyncioTestCase):
    async def test_wrong_label_fails_even_when_feedback_is_legal(self):
        source = '#1. Game 1:\n[White "White"]\n1. a3 *\nReview: Inaccuracy\n'
        with patch.object(Path, 'read_text', return_value=source):
            games = read_games(Path('games.txt'))
        evaluator = StockfishEvaluator.__new__(StockfishEvaluator)
        evaluator.engine = Mock()
        evaluator.close = Mock()
        evaluator.evaluate_position = lambda board, **options: evaluator._heuristic_fallback(board)
        with TemporaryDirectory() as directory, \
             patch('tools.audit_supplied_games.ARTIFACT_DIR', Path(directory)), \
             patch('tools.audit_supplied_games.read_games', return_value=games), \
             patch('tools.audit_supplied_games.StockfishEvaluator', return_value=evaluator), \
             patch('backend.services.analyzer.check_book_move', return_value=None), \
             patch('builtins.print'):
            with self.assertRaisesRegex(AssertionError, '1/1 reference labels still differ'):
                await run(Path('games.txt'), 'mismatched')
            self.assertTrue((Path(directory) / 'mismatched_moves.csv').is_file())
        evaluator.close.assert_called_once()


if __name__ == '__main__':
    unittest.main()
