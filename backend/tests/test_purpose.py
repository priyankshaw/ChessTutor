import unittest
from pathlib import Path

import chess
import chess.pgn

from backend.engine.explainer import generate_heuristic_explanation
from backend.engine.move_evidence import attacks
from backend.engine.purpose import complete_effect, prevention_purpose


class PurposeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (Path(__file__).parent / 'data' / 'stockfish_1800_review.pgn').open() as source:
            cls.game = chess.pgn.read_game(source)
        cls.moves = list(cls.game.mainline_moves())

    def board_at(self, ply):
        board = self.game.board()
        for move in self.moves[:ply]:
            board.push(move)
        return board

    def verify_plan(self, board, plan):
        replay = board.copy()
        for index, san in enumerate(plan['line']):
            replay.push_san(san)
            if index == plan['arrival_index']:
                self.assertIn(chess.parse_square(plan['target']), attacks(replay, chess.parse_square(plan['landing'])))
        self.assertEqual(replay.piece_at(chess.parse_square(plan['landing'])), chess.Piece(chess.PAWN, board.turn))

    def test_move_twelve_h3_names_the_future_bishop_plan(self):
        board = self.board_at(22)
        h3 = board.parse_san('h3')
        after = board.copy()
        after.push(h3)
        self.assertNotIn(chess.Move.from_uci('c8g4'), after.legal_moves)
        plan = prevention_purpose(board, h3)
        self.assertIn('Guards g4 against a future bishop attack', plan['text'])
        self.assertIn('knight on f3', plan['text'])
        self.assertNotIn('hxg4', plan['text'])
        self.assertIn('Bg4', plan['line'])
        self.assertEqual(plan['line'][-1], 'hxg4')
        self.assertIn(plan['line'][1], ['d6', 'd5'])
        self.verify_plan(board, plan)

    def test_immediate_plan_has_no_future_preparation_claim(self):
        board = self.board_at(32)
        plan = prevention_purpose(board, board.parse_san('h3'))
        self.assertEqual(plan['line'], ['h3', 'Bg4', 'hxg4'])
        self.assertNotIn('future', plan['text'])
        self.verify_plan(board, plan)

    def test_same_purpose_works_for_black(self):
        board = self.board_at(22).mirror()
        plan = prevention_purpose(board, board.parse_san('h6'))
        self.assertIn('Guards g5 against a future bishop attack', plan['text'])
        self.assertIn('knight on f6', plan['text'])
        self.verify_plan(board, plan)

    def test_pinned_pawn_cannot_be_sold_as_a_preventive_capture(self):
        board = chess.Board('2b3kr/3p4/8/8/8/5N2/7P/7K w - - 0 1')
        move = board.parse_san('h3')
        self.assertIsNone(prevention_purpose(board, move))
        self.assertNotIn('Bg4', complete_effect(board, move)['text'])

    def test_complete_toggle_preserves_short_and_enriches_engine_steps(self):
        board = self.board_at(22)
        move = board.parse_san('O-O')
        after = board.copy()
        after.push(move)
        best = {'move_uci': board.parse_san('h3').uci(), 'move_san': 'h3', 'pv_san': ['h3', 'd6', 'O-O']}
        explanation = generate_heuristic_explanation(board, after, move, best, None, 'excellent')
        self.assertIn('Guards g4 against a future bishop attack', explanation['why_best'])
        self.assertIn('Guards g4 against a future bishop attack', explanation['complete_why_best'])
        self.assertIn('knight on f3', explanation['complete_why_best'])
        self.assertIn('Guards g4', explanation['best_steps'][0]['complete_text'])
        self.assertIn('Castles', explanation['complete_why_played'])
        self.assertNotIn('h3 instead', explanation['complete_why_played'])
        self.assertNotIn(explanation['complete_why_best'], explanation['complete_why_played'])
        for field in ['complete_why_played', 'complete_why_best']:
            self.assertLessEqual(len(explanation[field].split()), 40)
        for plan in explanation['complete_evidence']:
            self.verify_plan(board, plan)

    def test_king_guard_that_cannot_recapture_is_not_an_actual_defender(self):
        board = chess.Board('4qk2/8/8/5N2/8/8/8/K3R3 w - - 0 1')
        text = complete_effect(board, board.parse_san('Nd6'))['text']
        self.assertIn('queen on e8', text)
        after = board.copy()
        after.push_san('Nd6')
        after.turn = chess.WHITE
        after.push_san('Nxe8')
        self.assertNotIn(chess.Move.from_uci('f8e8'), after.legal_moves)
        self.assertNotIn('defended by the king', text)

    def test_castling_explains_shelter_without_a_pawn_square_list(self):
        board = chess.Board('r3k2r/8/8/8/8/8/PPP5/R3K2R w KQkq - 0 1')
        text = complete_effect(board, board.parse_san('O-O-O'))['text']
        self.assertIn('shelter your king', text)
        self.assertNotIn('a2', text)
        self.assertNotIn('b2', text)

    def test_castling_without_pawn_cover_does_not_claim_shelter(self):
        board = chess.Board('r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1')
        text = complete_effect(board, board.parse_san('O-O'))['text']
        self.assertIn('lacks pawn cover', text)

    def test_opening_knight_names_the_supported_pawn_advance(self):
        board = self.board_at(4)
        text = complete_effect(board, board.parse_san('Nc3'))['text']
        self.assertIn('Supports e4', text)
        self.assertIn('defended by the knight on c3', text)

    def test_central_pawn_preserves_its_main_space_purpose(self):
        board = self.board_at(8)
        text = complete_effect(board, board.parse_san('e4'))['text']
        self.assertIn('Claims central space on e4', text)
        self.assertNotIn('discourage Nd5', text)

    def test_g6_explains_bishop_development_and_names_the_blocker(self):
        board = self.board_at(3)
        text = complete_effect(board, board.parse_san('g6'))['text']
        self.assertIn('Clears g7 for ...Bg7', text)
        self.assertIn('knight on f6', text)

    def test_b3_explains_the_other_long_diagonal(self):
        board = chess.Board()
        text = complete_effect(board, board.parse_san('b3'))['text']
        self.assertIn('Clears b2 for Bb2', text)
        self.assertIn('long diagonal', text)
        self.assertIn("opponent's pawn on g7", text)

    def test_attack_on_queen_takes_priority_over_a_new_pawn_defender(self):
        board = self.board_at(45)
        text = complete_effect(board, board.parse_san('Rf5'))['text']
        self.assertIn('queen on g5', text)
        self.assertNotIn('defender', text)

    def test_check_cannot_be_replaced_with_a_secondary_capture(self):
        board = self.board_at(53)
        text = complete_effect(board, board.parse_san('Qg5+'))['text']
        self.assertIn('with check', text)
        self.assertIn('queen on d2', text)

    def test_complete_preserves_capture_warning_for_the_moved_knight(self):
        board = self.board_at(94)
        text = complete_effect(board, board.parse_san('Nd3'), reply_info={'move_uci': 'c5d3'})['text']
        self.assertEqual(text, 'Nxd3 can capture this knight on d3.')

    def test_rook_support_names_the_rook_without_repeating_file_obstructions(self):
        board = self.board_at(53)
        text = complete_effect(board, board.parse_san('Raf8'))['text']
        self.assertEqual(text, 'Supports your rook on f5 along the f-file.')

    def test_blocking_check_takes_priority_over_incidental_piece_activity(self):
        board = self.board_at(58)
        text = complete_effect(board, board.parse_san('Ng3'))['text']
        self.assertEqual(text, "Blocks the queen's check with your knight on g3.")

    def test_queenside_pawn_break_is_not_called_central(self):
        board = self.board_at(84)
        move = board.parse_san('Nc1')
        after = board.copy()
        after.push(move)
        best = {'move_uci': board.parse_san('b4').uci(), 'move_san': 'b4', 'pv_san': ['b4']}
        explanation = generate_heuristic_explanation(board, after, move, best, None, 'mistake')
        self.assertIn('queenside pawn tension', explanation['complete_why_best'])
        self.assertNotIn('central pawn tension', explanation['complete_why_best'])


if __name__ == '__main__':
    unittest.main()
