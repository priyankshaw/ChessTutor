"""Regressions found in the two additional public PriyankShaw8 games."""
import io
import unittest

import chess
import chess.pgn

from backend.engine.explainer import generate_heuristic_explanation
from backend.engine.move_evidence import concise_effect
from backend.engine.purpose import complete_effect

ITALIAN = '1. e4 e5 2. Nf3 Nc6 3. Bc4 Nf6 4. d3 Bc5 5. a3 a5 6. O-O d6 7. Be3 Bxe3 8. fxe3 O-O 9. Ng5 Be6 10. Bxe6 fxe6 11. Nxe6 Qe7 12. Nxf8 Rxf8'
PROMOTION = '1. d4 d5 2. Nc3 c5 3. dxc5 e5 4. e4 d4 5. Nd5 Bxc5 6. Nf3 Nf6 7. Bg5 Nbd7 8. Bb5 Qa5+ 9. Nc3 dxc3 10. Bxd7+ Nxd7 11. Nxe5 cxb2+ 12. Kf1 bxa1=Q 13. Qxa1 Nxe5 14. Qxe5+ Be6 15. g3 O-O 16. Kg2 Rae8 17. Rd1 Bh3+'


def position(pgn, ply):
    game = chess.pgn.read_game(io.StringIO(pgn))
    board = game.board()
    for move in list(game.mainline_moves())[:ply]:
        board.push(move)
    return board


class ProfileContextTests(unittest.TestCase):
    def test_pawn_capture_forks_queen_and_rook_instead_of_claiming_bishop_loss(self):
        board = position(ITALIAN, 20)
        move = board.parse_san('Nxe6')
        for text in (concise_effect(board, move), complete_effect(board, move)['text']):
            self.assertIn('pawn on e6', text)
            self.assertIn('forks the queen on d8 and rook on f8', text)
            self.assertNotIn('losing material', text)

    def test_repeated_exchange_does_not_double_count_the_already_traded_bishop(self):
        board = position(ITALIAN, 20)
        board.remove_piece_at(chess.F8)
        text = complete_effect(board, board.parse_san('Nxe6'))['text']
        self.assertNotIn('Trades your bishop', text)
        self.assertNotIn('losing material', text)
        self.assertIn('pawn on e6', text)

    def test_capture_of_promoted_piece_does_not_claim_rook_for_queen_profit(self):
        for promotion in ('Q', 'N'):
            with self.subTest(promotion=promotion):
                board = position(PROMOTION, 23)
                board.push_san(f'bxa1={promotion}')
                text = complete_effect(board, board.parse_san('Qxa1'))['text']
                self.assertIn('promoted queen' if promotion == 'Q' else 'promoted knight', text)
                self.assertNotIn('gaining material', text)
                self.assertNotIn('Trades your rook', text)

    def test_promotion_capture_names_the_rook_taken(self):
        board = position(PROMOTION, 23)
        text = complete_effect(board, board.parse_san('bxa1=Q'))['text']
        self.assertIn('Captures the rook on a1', text)
        self.assertIn('promotes to a queen', text)

    def test_check_is_visible_even_when_the_checking_bishop_can_be_taken(self):
        board = position(PROMOTION, 33)
        move = board.parse_san('Bh3+')
        text = concise_effect(board, move, {'move_uci': 'g2h3'})
        self.assertEqual(text, 'Checks the king, letting your rook on e8 attack the queen on e5.')
        self.assertEqual(complete_effect(board, move, reply_info={'move_uci': 'g2h3'})['text'], text)

    def test_discovered_attack_and_forcing_check_both_mirror_correctly(self):
        board = position(PROMOTION, 33).mirror()
        move = board.parse_san('Bh6+')
        self.assertEqual(concise_effect(board, move), 'Checks the king, letting your rook on e1 attack the queen on e4.')

    def test_bishop_offer_names_the_exchange_and_major_piece_fork(self):
        board = position(ITALIAN, 17)
        move = board.parse_san('Be6')
        after = board.copy()
        after.push(move)
        best = {'move_uci': 'c6e7', 'pv_san': ['Ne7', 'Qe1', 'h6']}
        reply = {'best_move': {'move_uci': 'c4e6', 'pv_san': ['Bxe6', 'fxe6', 'Nxe6', 'Qd7']}}
        explanation = generate_heuristic_explanation(board, after, move, best, reply, 'blunder')
        self.assertEqual(explanation['teaching']['theme'], 'Avoid the fork')
        self.assertIn('Nxe6 after the bishop exchange', explanation['why_played'])
        self.assertIn('queen on d8 and rook on f8', explanation['why_played'])
        self.assertIn('bishop on c8', explanation['why_best'])
        self.assertNotIn('pawn shield', explanation['why_played'])
        self.assertIn('not a forced line', explanation['teaching']['evidence'][0])
        self.assertIn('Bxe6 fxe6 Nxe6', explanation['teaching']['evidence'][0])

    def test_best_recapture_does_not_suggest_that_recapturing_causes_the_loss(self):
        board = position(ITALIAN, 23)
        text = complete_effect(board, board.parse_san('Rxf8'))['text']
        self.assertEqual(text, 'Recaptures the knight; the exchange costs a rook for a knight.')


if __name__ == '__main__':
    unittest.main()
