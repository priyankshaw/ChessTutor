import unittest
from pathlib import Path

import chess
import chess.pgn

from backend.engine.explainer import generate_heuristic_explanation
from backend.engine.purpose import complete_effect


class BeginnerReadabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (Path(__file__).parent / 'data' / 'ragozin_beginner_review.pgn').open() as source:
            cls.game = chess.pgn.read_game(source)
        cls.moves = list(cls.game.mainline_moves())

    def board_at(self, ply):
        board = self.game.board()
        for move in self.moves[:ply]:
            board.push(move)
        return board

    def test_bishop_chase_does_not_narrate_the_routine_recapture(self):
        board = self.board_at(10)
        text = complete_effect(board, board.parse_san('a3'))['text']
        self.assertEqual(text, 'Chases the bishop on b4 with your a-pawn.')
        self.assertNotIn('met by', text)
        self.assertNotIn('axb4', text)

    def test_central_capture_does_not_pad_an_equal_pawn_exchange(self):
        board = self.board_at(12)
        text = complete_effect(board, board.parse_san('cxd5'), reply_info={'move_uci': 'e6d5'})['text']
        self.assertEqual(text, "Removes the opponent's central pawn on d5.")
        self.assertNotIn('exd5', text)

    def test_pawn_recapture_prioritizes_the_bishop_it_attacks(self):
        board = self.board_at(16)
        text = complete_effect(board, board.parse_san('bxc3'))['text']
        self.assertEqual(text, 'Recaptures the knight and attacks the bishop on b4.')

    def test_recapture_into_centre_names_the_squares_it_controls(self):
        board = self.board_at(22)
        text = complete_effect(board, board.parse_san('exd4'))['text']
        self.assertEqual(text, 'Recaptures on d4, giving your pawn control of c5 and e5.')

    def test_knight_recapture_compares_its_pawn_chase_with_pawn_control(self):
        for mirrored in (False, True):
            with self.subTest(mirrored=mirrored):
                board = self.board_at(13)
                if mirrored:
                    board = board.mirror()
                played = board.parse_san('Nxd4' if mirrored else 'Nxd5')
                after = board.copy()
                after.push(played)
                best = {'move_uci': board.parse_san('exd4' if mirrored else 'exd5').uci()}
                reply = {'best_move': {'move_uci': after.parse_san('Bd7' if mirrored else 'Bd2').uci()}}
                explanation = generate_heuristic_explanation(board, after, played, best, reply, 'inaccuracy')
                self.assertEqual(explanation['teaching']['theme'], 'Recapture choice')
                self.assertIn('Black can chase it with e5' if mirrored else 'White can chase it with e4', explanation['why_played'])
                self.assertIn('controlling c5 and e5' if mirrored else 'controlling c4 and e4', explanation['why_best'])
                self.assertIn('f3 to defend h2' if mirrored else 'f6 to defend h7', explanation['why_best'])
                self.assertNotIn('Engine reply', explanation['why_played'])
                self.assertNotIn('Bd7' if mirrored else 'Bd2', explanation['why_played'])
                proof = board.copy()
                for san in explanation['teaching']['comparison_line']:
                    proof.push_san(san)
                self.assertEqual(proof.piece_at(chess.E5 if mirrored else chess.E4), chess.Piece(chess.PAWN, board.turn))

    def test_quiet_reply_cannot_replace_the_played_moves_effect(self):
        board = self.board_at(13)
        played = board.parse_san('Nxd5')
        after = board.copy()
        after.push(played)
        best = {'move_uci': board.parse_san('Na5').uci()}
        reply = {'best_move': {'move_uci': after.parse_san('Bd2').uci()}}
        explanation = generate_heuristic_explanation(board, after, played, best, reply, 'inaccuracy')
        self.assertNotIn('Engine reply', explanation['why_played'])
        self.assertNotIn('Bd2', explanation['why_played'])
        self.assertIn('Misses attacking', explanation['why_played'])
        self.assertIn('queen on b3', explanation['why_played'])

    def test_recapture_tradeoff_is_explained_even_below_the_inaccuracy_threshold(self):
        board = self.board_at(13)
        move = board.parse_san('Nxd5')
        after = board.copy()
        after.push(move)
        best = {'move_uci': 'e6d5', 'pv_san': ['exd5', 'Bd3']}
        explanation = generate_heuristic_explanation(board, after, move, best, None, 'good')
        self.assertEqual(explanation['teaching']['theme'], 'Recapture choice')
        self.assertEqual(explanation['teaching']['label'], 'Trade-off')
        self.assertIn('White can chase it with e4', explanation['why_played'])
        self.assertIn('f6 to defend h7', explanation['why_best'])

    def test_good_alternative_does_not_get_missed_opportunity_criticism(self):
        board = self.board_at(13)
        move = board.parse_san('Nxd5')
        after = board.copy()
        after.push(move)
        explanation = generate_heuristic_explanation(board, after, move,
            {'move_uci': board.parse_san('Na5').uci()}, None, 'good')
        self.assertNotIn('Misses', explanation['why_played'])
        self.assertNotIn('Misses', explanation['complete_why_played'])
        self.assertIn('pawn on d5', explanation['why_played'])

    def test_rook_for_bishop_is_an_offer_not_a_routine_equal_exchange(self):
        board = self.board_at(28)
        text = complete_effect(board, board.parse_san('Rxe7'), reply_info={'move_uci': 'd8e7', 'pv_san': ['Qxe7', 'Bg5']})['text']
        self.assertIn('Offers your rook for a bishop', text)
        self.assertIn('Bg5 attacks the queen on e7', text)
        self.assertNotIn('making this an exchange', text)

    def test_recapturing_rook_explains_material_gain(self):
        board = self.board_at(29)
        text = complete_effect(board, board.parse_san('Qxe7'))['text']
        self.assertEqual(text, 'Trades your bishop for a rook, gaining material.')

    def test_already_captured_pawn_cannot_still_attack_e6(self):
        board = self.board_at(13)
        move = board.parse_san('Nxd5')
        after = board.copy()
        after.push(move)
        best = {'move_uci': 'e6d5', 'pv_san': ['exd5', 'Bd3']}
        explanation = generate_heuristic_explanation(board, after, move, best, None, 'inaccuracy')
        self.assertNotIn('Leaves your pawn on e6 under attack', explanation['why_played'])
        self.assertNotIn('Resolve the attack', explanation['teaching']['theme'])

    def test_back_rank_mate_names_the_lost_guard_and_real_rook_defence(self):
        board = self.board_at(30)
        move = board.parse_san('Ng5')
        after = board.copy()
        after.push(move)
        best = {'move_uci': 'c1g5', 'pv_san': ['Bg5', 'Qd6']}
        reply = {'best_move': {'move_uci': 'e7e1', 'pv_san': ['Qe1#']}}
        explanation = generate_heuristic_explanation(board, after, move, best, reply, 'blunder')
        self.assertIn('Stops defending e1 with your knight', explanation['why_played'])
        self.assertIn('clears c1', explanation['why_best'])
        self.assertIn('rook on a1', explanation['why_best'])
        self.assertIn('Rxe1', explanation['why_best'])
        self.assertNotIn('defending d4', explanation['why_best'])
        replay = board.copy()
        for san in explanation['teaching']['comparison_line']:
            replay.push_san(san)
        self.assertEqual(replay.piece_at(chess.E1), chess.Piece(chess.ROOK, chess.WHITE))
        self.assertFalse(replay.is_checkmate())

    def test_good_defender_explanation_preserved(self):
        board = self.board_at(10)
        text = complete_effect(board, board.parse_san('e3'))['text']
        self.assertEqual(text, "Adds a defender to your pawn on d4 against the opponent's knight on c6.")

    def test_forced_king_move_explains_check_and_why_bishop_cannot_be_taken(self):
        board = self.board_at(27)
        text = complete_effect(board, board.parse_san('Kh8'))['text']
        self.assertIn("Only legal escape from the bishop's check", text)
        self.assertIn('queen on c2 guards h7', text)
        self.assertNotIn('Attacks the bishop', text)


if __name__ == '__main__':
    unittest.main()
