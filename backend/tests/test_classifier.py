import unittest
from pathlib import Path

import chess
import chess.pgn

from backend.engine.classifier import classify_move, loses_moved_piece
from backend.engine.evaluator import cp_to_win_percent


class ClassifierTests(unittest.TestCase):
    def classify(self, before, san, best_san, best_cp, played_cp):
        move = before.parse_san(san)
        after = before.copy()
        after.push(move)
        return classify_move(before, after, move, before.parse_san(best_san).uci(), [],
                             cp_to_win_percent(played_cp, None), cp_to_win_percent(best_cp, None),
                             played_cp, best_cp)

    def test_nxd3_check_is_an_exchange_not_an_automatic_blunder(self):
        with (Path(__file__).parent / 'data' / 'stockfish_1800_review.pgn').open() as source:
            game = chess.pgn.read_game(source)
        before = game.board()
        for move in list(game.mainline_moves())[:19]:
            before.push(move)
        move = before.parse_san('Nxd3+')
        after = before.copy()
        after.push(move)
        self.assertFalse(loses_moved_piece(before, after, move))
        self.assertNotIn(chess.Move.from_uci('e5f6'), after.legal_moves)
        for san in ['Qxd3', 'Ne8']:
            after.push_san(san)
        self.assertEqual(after.piece_at(chess.E8), chess.Piece(chess.KNIGHT, chess.BLACK))
        result = self.classify(before, 'Nxd3+', 'Ng4', 0, -78)
        self.assertEqual(result['classification'], 'inaccuracy')

    def test_attack_flag_alone_cannot_make_a_blunder(self):
        before = chess.Board('6k1/8/8/7p/8/8/4Q3/6K1 w - - 0 1')
        result = self.classify(before, 'Qg4+', 'Qe8+', 0, -70)
        self.assertEqual(result['classification'], 'inaccuracy')

    def test_severe_evaluation_loss_is_still_a_blunder(self):
        before = chess.Board('6k1/8/8/7p/8/8/4Q3/6K1 w - - 0 1')
        result = self.classify(before, 'Qg4+', 'Qe8+', 0, -350)
        self.assertEqual(result['classification'], 'blunder')

    def test_pinned_attacker_cannot_capture(self):
        before = chess.Board('4k3/4n3/8/8/8/5Q2/8/K3R3 w - - 0 1')
        move = before.parse_san('Qd5')
        after = before.copy()
        after.push(move)
        self.assertTrue(after.is_attacked_by(chess.BLACK, chess.D5))
        self.assertFalse(loses_moved_piece(before, after, move))

    def test_recapture_of_a_more_valuable_attacker_is_not_a_piece_loss(self):
        before = chess.Board('6k1/8/8/8/6q1/8/4B1P1/6K1 w - - 0 1')
        move = before.parse_san('Bf3')
        after = before.copy()
        after.push(move)
        self.assertFalse(loses_moved_piece(before, after, move))
        after.push_san('Qxf3')
        self.assertIn(after.parse_san('gxf3'), after.legal_moves)


if __name__ == '__main__':
    unittest.main()
