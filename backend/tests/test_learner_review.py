"""Regressions from the 160-ply review: real castling and a queen/pawn trade."""
import unittest
from pathlib import Path

import chess
import chess.pgn

from backend.engine.explainer import generate_heuristic_explanation
from backend.engine.move_evidence import concise_effect
from backend.engine.teaching import queen_pawn_trade


class LearnerReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (Path(__file__).parent / 'data' / 'stockfish_1800_long_review.pgn').open() as source:
            cls.game = chess.pgn.read_game(source)
        cls.moves = list(cls.game.mainline_moves())
        assert not cls.game.errors and len(cls.moves) == 160

    def board_at(self, ply):
        board = self.game.board()
        for move in self.moves[:ply]:
            board.push(move)
        return board

    def english_at(self, ply):
        with (Path(__file__).parent / 'data' / 'profile_english_review.pgn').open() as source:
            game = chess.pgn.read_game(source)
        self.assertFalse(game.errors)
        board = game.board()
        for move in list(game.mainline_moves())[:ply]:
            board.push(move)
        return board

    def explain(self, board, played, best_line, reply_line=(), classification='inaccuracy'):
        move = board.parse_san(played)
        after = board.copy()
        after.push(move)
        best = {'move_uci': board.parse_san(best_line[0]).uci(), 'pv_san': list(best_line)}
        reply = {'best_move': {'move_uci': after.parse_san(reply_line[0]).uci(), 'pv_san': list(reply_line)}} if reply_line else None
        result = generate_heuristic_explanation(board, after, move, best, reply, classification)
        for field in ('why_played', 'why_best'):
            self.assertLessEqual(len(result[field].split()), 30)
            self.assertLessEqual(len(result[f'complete_{field}'].split()), 40)
        return result

    def test_castling_is_not_blocked_by_an_already_developed_bishop(self):
        for mirrored in (False, True):
            with self.subTest(mirrored=mirrored):
                board = self.board_at(17)
                if mirrored:
                    board = board.mirror()
                result = self.explain(board, 'O-O', ['Bxc6+', 'bxc6'] if mirrored else ['Bxc3+', 'bxc3'])
                self.assertNotIn('undeveloped', result['why_played'])
                self.assertNotIn('blocked', result['why_played'])
                self.assertIn('Castles', result['why_played'])
                self.assertIn('doubled pawns', result['why_best'])
                self.assertIn('cannot defend each other', result['complete_why_best'])
                self.assertNotIn('before', result['why_best'])

    def test_development_really_clears_a_blocked_castling_path(self):
        board = chess.Board('r3k2r/pppppppp/8/8/8/8/PPPPPPPP/R1BQK1NR w KQkq - 0 1')
        result = self.explain(board, 'a3', ['Nf3'])
        self.assertEqual(result['teaching']['theme'], 'Development')
        self.assertIn('knight on g1 undeveloped', result['why_played'])
        self.assertIn('making O-O available', result['why_best'])

    def test_losing_castling_rights_is_not_a_blocked_development_claim(self):
        board = chess.Board('r3k2r/pppppppp/8/8/8/7P/PPPPPPP1/R1BQK1NR w KQkq - 0 1')
        result = self.explain(board, 'Rh2', ['Nf3'])
        self.assertNotIn('castling is still blocked', result['why_played'])

    def test_queen_trade_acknowledges_pawn_capture_and_attack_with_legal_compensation(self):
        for mirrored in (False, True):
            with self.subTest(mirrored=mirrored):
                board = self.board_at(32)
                played = 'Qd3'
                line = ['Qb2', 'Qf6', 'Rad1']
                proof = ['Qb2', 'Nxc4', 'Qxb7']
                if mirrored:
                    board = board.mirror()
                    played, line, proof = 'Qd6', ['Qb7', 'Qf3', 'Rad8'], ['Qb7', 'Nxc5', 'Qxb2']
                result = self.explain(board, played, line)
                for field in ('why_best', 'complete_why_best'):
                    self.assertIn('hits the queen', result[field])
                    self.assertIn('recovers a pawn', result[field])
                    self.assertIn('rook on a1' if mirrored else 'rook on a8', result[field])
                    self.assertNotIn('wins the rook', result[field])
                self.assertEqual(result['teaching']['comparison_line'], proof)
                replay = board.copy()
                for san in proof:
                    replay.push_san(san)
                self.assertNotIn('forced', result['why_best'])

    def test_defending_c4_matters_more_than_attacking_the_defended_g6_pawn(self):
        board = self.board_at(32)
        result = self.explain(board, 'Qd3', ['Qb2', 'Qf6', 'Rad1'])
        for field in ('why_played', 'complete_why_played'):
            self.assertIn('pawn on c4', result[field])
            self.assertIn('knight on b6', result[field])
            self.assertNotIn('win', result[field])
        self.assertIn('pawn on c4', concise_effect(board, board.parse_san('Qd3')))

    def test_countercapture_is_not_recommended_when_it_loses_the_queen(self):
        board = self.board_at(32)
        board.set_piece_at(chess.A6, chess.Piece(chess.BISHOP, chess.BLACK))
        self.assertIsNone(queen_pawn_trade(board, board.parse_san('Qb2')))

    def test_structural_claim_requires_a_legal_pawn_recapture(self):
        board = self.board_at(17)
        capture = board.parse_san('Bxc3+')
        for bad_reply in ({'move_uci': 'a7c3'}, {'move_uci': 'd1c3'}, None):
            text = concise_effect(board, capture, bad_reply)
            self.assertNotIn('doubled', text)

    def test_queen_recapture_cannot_claim_profit_when_the_queen_is_traded_next(self):
        board = self.board_at(76)
        result = self.explain(board, 'Qxf3', ['Qg3', 'Qxg3+', 'Kxg3'], ['Nxf3'])
        for field in ('why_played', 'complete_why_played'):
            self.assertIn('Exchanges queens', result[field])
            self.assertIn('Nxf3', result[field])
            self.assertNotIn('gaining material', result[field])

    def test_queen_offer_is_a_trade_with_a_verified_recapture(self):
        board = self.board_at(55)
        result = self.explain(board, 'Qe5', ['Ne5'], ['Qxe5', 'dxe5'])
        self.assertTrue(result['why_played'].startswith('Offers a queen trade on e5.'))
        self.assertNotIn(result['why_best'], result['why_played'])
        self.assertTrue(result['why_best'])
        self.assertEqual([step['san'] for step in result['refutation_steps'][:2]], ['Qxe5', 'dxe5'])

    def test_passed_pawn_explains_promotion_goal_in_both_colors(self):
        for mirrored in (False, True):
            board = self.board_at(111)
            if mirrored:
                board = board.mirror()
            move = board.parse_san('a6' if mirrored else 'a3')
            text = concise_effect(board, move)
            self.assertIn('passed a-pawn', text)
            self.assertIn('promotion on a8' if mirrored else 'promotion on a1', text)

    def test_blockade_and_king_promotion_defence_explain_the_pawn_they_stop(self):
        board = self.board_at(130)
        blockade = concise_effect(board, board.parse_san('Bb1'))
        self.assertEqual(blockade, 'Blocks the pawn on b2 from promoting on b1.')
        guard = concise_effect(board, board.parse_san('Kc2'))
        self.assertIn('Guards b1 against promotion', guard)
        self.assertIn('Kxb1', guard)

    def test_pawn_is_not_passed_when_a_neighboring_enemy_pawn_can_stop_it(self):
        board = self.board_at(111)
        board.set_piece_at(chess.B2, chess.Piece(chess.PAWN, chess.WHITE))
        self.assertNotIn('passed', concise_effect(board, board.parse_san('a3')))

    def test_best_move_reuses_its_legal_pv_instead_of_omitting_the_recapture(self):
        board = self.board_at(76)
        result = self.explain(board, 'Qxf3', ['Qxf3', 'Nxf3'], classification='good')
        self.assertIn('Exchanges queens', result['complete_why_played'])
        self.assertEqual(result['refutation_steps'][0]['san'], 'Nxf3')

    def test_queen_trade_can_lose_the_recapturing_rook(self):
        board = self.english_at(54)
        result = self.explain(board, 'Qxg6+', ['Qg5', 'Qf6', 'Qc1'], ['Qxg6', 'Rxg6+', 'Kxg6'], 'blunder')
        self.assertEqual(result['teaching']['theme'], 'Exchange cost')
        self.assertIn('loses your rook on g6 to Kxg6', result['why_played'])
        self.assertIn('rook on g3', result['complete_why_best'])

    def test_best_queen_recapture_explains_rook_payoff_without_free_queen_claim(self):
        board = self.english_at(55)
        result = self.explain(board, 'Qxg6', ['Qxg6', 'Rxg6+', 'Kxg6'], classification='best')
        for field in ('why_played', 'complete_why_played', 'why_best', 'complete_why_best'):
            self.assertIn('trades queens', result[field])
            self.assertIn('wins the rook on g6', result[field])
            self.assertNotIn('pawn for a queen', result[field])

    def test_queen_capture_countercapture_is_conditional_and_replayable(self):
        board = self.english_at(53)
        result = self.explain(board, 'f5', ['Qxg3', 'Qd1', 'Qg5'], ['Qg5', 'Qf6', 'Qc1'], 'miss')
        self.assertIn('A possible line', result['complete_why_best'])
        self.assertIn('trades queens and wins the rook on g3', result['why_best'])
        self.assertEqual(result['teaching']['comparison_line'], ['Qxg3', 'fxg3', 'gxh5'])
        replay = board.copy()
        for san in result['teaching']['comparison_line']:
            replay.push_san(san)

    def test_pawn_escape_square_has_a_legal_check_and_king_reply(self):
        board = self.board_at(40)
        result = self.explain(board, 'Rb4', ['g3', 'Qe1+', 'Kg2'], classification='mistake')
        self.assertIn('Creates g2 as an escape square', result['why_best'])
        self.assertIn('Qe1+', result['complete_why_best'])
        self.assertEqual(result['teaching']['comparison_line'], ['g3', 'Qe1+', 'Kg2'])

    def test_alternative_bishop_move_names_the_queen_pin(self):
        board = self.board_at(17)
        result = self.explain(board, 'O-O', ['Bg4', 'Be2'])
        self.assertIn('Pins the knight on f3 to the queen on d1', result['complete_why_best'])
        self.assertIn('leaving that line would expose the queen', result['why_best'])

    def test_qb3_alternative_explains_compensation_without_claiming_a_queen_attack(self):
        board = self.board_at(32)
        result = self.explain(board, 'Qd3', ['Qb3', 'Qf6', 'Rad1'])
        self.assertIn('recovers a pawn', result['complete_why_best'])
        self.assertNotIn('hits the queen', result['why_best'])
        self.assertEqual(result['teaching']['comparison_line'], ['Qb3', 'Nxc4', 'Qxb7'])

    def test_a_secondary_queen_pin_does_not_hide_a_forcing_check(self):
        board = chess.Board('5k2/8/8/6R1/8/6n1/K7/6q1 w - - 0 1')
        text = concise_effect(board, board.parse_san('Rg8+'))
        self.assertIn('check', text)
        self.assertNotIn('Pins', text)


if __name__ == '__main__':
    unittest.main()
