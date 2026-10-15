"""Both review and live searches share the supported depth range."""
import unittest
from unittest.mock import patch

from pydantic import ValidationError

from backend.engine.evaluator import StockfishEvaluator


class SearchDepthValidationTests(unittest.TestCase):
    def test_review_and_live_depth_bounds_match(self):
        with patch.object(StockfishEvaluator, '_init_engine'):
            from backend.main import AnalyzeRequest, EvaluateMoveRequest
        for request, fields in [(AnalyzeRequest, {'pgn': '1. e4 *'}),
                                (EvaluateMoveRequest, {'fen_before': 'fixture', 'move_uci': 'e2e4'})]:
            for depth in (10, 14, 22):
                self.assertEqual(request(**fields, depth=depth).depth, depth)
            for depth in (8, 9, 23):
                with self.assertRaises(ValidationError):
                    request(**fields, depth=depth)


if __name__ == '__main__':
    unittest.main()
