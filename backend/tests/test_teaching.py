import unittest
from pathlib import Path

import chess
import chess.pgn

from backend.engine.explainer import generate_heuristic_explanation
from backend.engine.teaching import future_pawn_challengers, legal_line


class TeachingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (Path(__file__).parent / 'data' / 'stockfish_1800_review.pgn').open() as source:
            cls.game = chess.pgn.read_game(source)
        cls.moves = list(cls.game.mainline_moves())

    def explain(self, index, best_san, reply_line=(), best_line=(), classification='mistake', board=None, move=None):
        if board is None:
            board = self.game.board()
            for played in self.moves[:index]:
                board.push(played)
        move = move or self.moves[index]
        after = board.copy()
        after.push(move)
        best = {'move_uci': board.parse_san(best_san).uci(), 'move_san': best_san,
                'pv_san': list(best_line) or [best_san]}
        reply = {'move_uci': after.parse_san(reply_line[0]).uci(), 'move_san': reply_line[0], 'pv_san': list(reply_line)} if reply_line else None
        result = generate_heuristic_explanation(board, after, move, best, {'best_move': reply} if reply else None, classification)
        self.assertLessEqual(len(result['why_played'].split()), 30)
        self.assertLessEqual(len(result['why_best'].split()), 30)
        return result

    def test_a4_explains_structural_cost_and_three_real_alternatives(self):
        for best_san in ('Bg5', 'Qc2', 'a3'):
            with self.subTest(best=best_san):
                result = self.explain(10, best_san, ['d6'], classification='inaccuracy')
                self.assertIn('knight foothold on b4', result['why_played'])
                self.assertIn('a3', result['why_played'])
                self.assertIn('b4', result['why_best'])
                self.assertEqual(result['teaching']['theme'], 'Pawn weaknesses')
                self.assertNotIn('castling', result['why_best'])
                self.assertTrue(result['teaching']['plan'][-1].endswith('b4'))

    def test_pawn_weakness_works_for_black(self):
        board = self.game.board()
        for move in self.moves[:10]:
            board.push(move)
        board = board.mirror()
        result = self.explain(10, 'Qc7', board=board, move=board.parse_san('a5'))
        self.assertIn('White a knight foothold on b5', result['why_played'])
        self.assertIn('a6', result['why_best'])

    def test_a_blocked_pawn_can_still_challenge_later(self):
        board = self.game.board()
        for move in self.moves[:10]:
            board.push(move)
        board.remove_piece_at(chess.C4)
        board.set_piece_at(chess.C2, chess.Piece(chess.PAWN, chess.WHITE))
        self.assertTrue(any(item['origin'] == chess.C2 for item in future_pawn_challengers(board, chess.WHITE, chess.B4)))
        result = self.explain(10, 'Bg5', board=board, move=board.parse_san('a4'))
        self.assertNotEqual(result['teaching']['theme'], 'Pawn weaknesses')

    def test_bishop_square_explains_exchange_and_castling(self):
        result = self.explain(14, 'Be2', ['d6'], classification='good')
        self.assertIn('bishop on d3', result['why_played'])
        self.assertIn('knight on b4', result['why_played'])
        self.assertIn('O-O available', result['why_best'])
        self.assertEqual(result['teaching']['label'], 'Trade-off')

    def test_reported_king_walk_explains_checks_and_castling_for_both_colors(self):
        with (Path(__file__).parent / 'data' / 'king_walk_review.pgn').open() as source:
            game = chess.pgn.read_game(source)
        before = game.board()
        for move in list(game.mainline_moves())[:13]:
            before.push(move)
        for mirrored in (False, True):
            board = before.mirror() if mirrored else before
            with self.subTest(mirrored=mirrored):
                result = self.explain(0, 'a3' if mirrored else 'a6',
                                      ['Qe7+'] if mirrored else ['Qe2+'],
                                      board=board, move=board.parse_san('Ke2' if mirrored else 'Ke7'),
                                      classification='blunder')
                self.assertEqual(result['teaching']['theme'], 'King safety')
                self.assertIn('Qe7+' if mirrored else 'Qe2+', result['why_played'])
                self.assertIn('gives up castling rights', result['why_played'])
                self.assertIn('preserves castling rights', result['why_best'])
                self.assertEqual(result['complete_why_played'], result['why_played'])
                self.assertNotIn('controls b5', result['why_played'])

    def test_king_move_feedback_does_not_invent_a_check_from_a_quiet_reply(self):
        with (Path(__file__).parent / 'data' / 'king_walk_review.pgn').open() as source:
            game = chess.pgn.read_game(source)
        before = game.board()
        for move in list(game.mainline_moves())[:13]:
            before.push(move)
        result = self.explain(0, 'a6', ['Nf3'], board=before, move=before.parse_san('Ke7'), classification='blunder')
        self.assertNotEqual(result['teaching']['theme'], 'King safety')

    def test_checking_exchange_leaves_time_to_retreat_the_other_knight(self):
        result = self.explain(19, 'Ng4', ['Qxd3', 'Ne8'], classification='blunder')
        self.assertIn('Trades your knight for a bishop with check', result['why_played'])
        self.assertIn('can still retreat with Ne8', result['why_played'])
        self.assertNotIn('no immediate recapture', result['why_played'])
        self.assertIn('bishop on e3', result['why_best'])
        self.assertIn('bishop on g7 against e5', result['why_best'])
        self.assertNotIn('Loose Pieces', result['proverb'])

    def test_useful_quiet_pawn_move_names_the_prevented_move(self):
        result = self.explain(32, 'h3', ['Bg4', 'exf6', 'exf6'])
        self.assertIn('Bg4', result['why_played'])
        self.assertIn('knight on f3', result['why_played'])
        self.assertIn('Guards g4 against a bishop attack on your knight on f3', result['why_best'])
        self.assertTrue(any('hxg4' in line['line'] for line in result['complete_evidence']))

    def test_recapturable_pawn_capture_compares_its_counterattack(self):
        result = self.explain(34, 'exf6', ['Bxf3', 'gxf3', 'fxe5', 'Qxe5'], classification='blunder')
        self.assertIn('bishop-for-knight trade on f3', result['why_played'])
        self.assertIn('doubled pawns on f2 and f3', result['why_played'])
        self.assertNotIn('pawn on e5 under attack', result['why_played'])
        self.assertIn('knight on g7', result['why_best'])
        self.assertEqual(result['teaching']['theme'], 'Create a counterattack')
        board = self.game.board()
        for move in self.moves[:35]:
            board.push(move)
        for san in ('fxe5', 'Qxe5'):
            board.push_san(san)

    def test_queen_tempo_compares_destination_of_the_same_queen(self):
        result = self.explain(38, 'Qg3', ['e4', 'Qg3', 'Nf5', 'Qe5'])
        self.assertIn('queen on d3 with tempo', result['why_played'])
        self.assertIn('avoids that attack', result['why_best'])

    def test_rook_tempo_names_the_queen_it_attacks(self):
        result = self.explain(42, 'Ne2', ['Rf5', 'Qe3', 'e5', 'Ne2'])
        self.assertIn('Rf5', result['why_played'])
        self.assertIn('queen on g5 with tempo', result['why_played'])
        self.assertIn('avoids that attack', result['why_best'])

    def test_king_shield_is_a_line_not_a_forced_claim(self):
        result = self.explain(44, 'Ne2', ['exf3', 'gxf3', 'Rae8', 'Nd1'], best_line=['Ne2', 'e5', 'dxe5'])
        self.assertIn('g2 pawn shield', result['why_played'])
        self.assertIn('keeps the g2', result['why_best'])
        self.assertIn('not asserted to be forced', result['teaching']['evidence'][0])

    def test_choice_of_recapture_names_attack_and_defence(self):
        result = self.explain(56, 'Nxd4', ['Rxf3', 'Ng3'], classification='miss')
        self.assertIn("knight's attack on f5", result['why_played'])
        self.assertIn('rook on f5 and defends f3', result['why_best'])

    def test_queen_trade_is_not_called_a_free_queen_loss(self):
        result = self.explain(62, 'Qc3', ['Qxe5', 'Rxe5', 'Rxf3', 'Rb1'], classification='inaccuracy')
        self.assertIn('queen exchange', result['why_played'])
        self.assertIn('f3', result['why_best'])
        self.assertNotIn('no immediate recapture', result['why_played'])

    def test_fallback_queen_trade_keeps_recaptures_in_the_supporting_line(self):
        result = self.explain(62, 'Qd2', ['Qxe5', 'Rxe5', 'Rxf3', 'Rb1'])
        self.assertTrue(result['why_played'].startswith('Offers a queen trade on e5.'))
        self.assertNotIn(result['why_best'], result['why_played'])
        self.assertTrue(result['why_best'])
        self.assertEqual([step['san'] for step in result['refutation_steps'][:2]], ['Qxe5', 'Rxe5'])
        self.assertNotIn('Engine reply', result['why_played'])

    def test_available_recapture_does_not_have_to_be_the_engine_reply(self):
        result = self.explain(80, 'Rxa5', ['Rxc1', 'Ra7', 'Rxa7', 'Nxc1'])
        self.assertIn('Nxc1 can recapture', result['why_played'])

    def test_counterattack_is_a_legal_replayable_proof(self):
        result = self.explain(78, 'Rc1', ['Nc7', 'Rg1', 'Nxa6', 'Kh3'])
        self.assertEqual(result['teaching']['comparison_line'], ['Rc1', 'Nc7', 'Rxc5'])
        board = self.game.board()
        for move in self.moves[:78]:
            board.push(move)
        for san in result['teaching']['comparison_line']:
            board.push_san(san)
        self.assertEqual(board.piece_at(chess.C5), chess.Piece(chess.ROOK, chess.WHITE))
        self.assertIn('available, not forced', result['teaching']['evidence'][0])

    def test_last_rook_exchange_explains_lost_counterplay(self):
        result = self.explain(82, 'Re1', ['Nxc5', 'b3', 'Rxb3', 'Kf2'])
        self.assertIn('last rook', result['why_played'])
        self.assertIn('remaining rook', result['why_best'])

    def test_illegal_engine_line_stops_before_inventing_consequences(self):
        board = chess.Board()
        self.assertEqual([step['san'] for step in legal_line(board, {'pv_san': ['e4', 'Qh1#', 'Nf3']})], ['e4'])

    def test_pawn_exchange_then_bishop_capture_explains_the_rook_cost(self):
        board = chess.Board('r4rk1/1p3ppp/6q1/3p1b2/3Pp3/P3PP2/3N2PP/R2Q1R1K w - - 0 21')
        result = self.explain(0, 'fxe4', ['exf3', 'Nxf3', 'Bxb1', 'Qxb1'],
                              ['fxe4', 'Bxe4', 'Nxe4', 'Qxe4'],
                              classification='blunder', board=board, move=board.parse_san('Rb1'))
        self.assertIn('costs your rook for a bishop', result['why_played'])
        self.assertIn('engine line', result['why_played'])
        self.assertIn('other replies are possible', result['teaching']['evidence'][0])

    def test_mating_knight_is_not_described_as_a_queen(self):
        board = chess.Board('r3k1nr/pp3pQp/4p3/4P3/1q1n4/1P3b2/P2N1PPP/R3KB1R w KQkq - 0 15')
        result = self.explain(0, 'Rc1', ['Nc2#'], classification='blunder',
                              board=board, move=board.parse_san('Qxh8'))
        self.assertIn('mating knight', result['teaching']['evidence'][0])

    def test_delayed_bishop_fork_explains_the_major_piece_threat(self):
        board = chess.Board('r4rk1/1p3ppp/6q1/3p1b2/3Pp3/P3PP2/3N2PP/R2Q1R1K w - - 0 21')
        for mirrored in (False, True):
            position = board.mirror() if mirrored else board
            reply = ['exf6', 'Nxf6', 'Bc7', 'Qe8'] if mirrored else ['exf3', 'Nxf3', 'Bc2', 'Qe1']
            result = self.explain(0, 'fxe5' if mirrored else 'fxe4', reply, classification='blunder',
                                  board=position, move=position.parse_san('Rb8' if mirrored else 'Rb1'))
            self.assertIn('forking your queen', result['why_played'])
            self.assertIn('rook on b8' if mirrored else 'rook on b1', result['why_played'])
            self.assertIn('legal engine continuation', result['teaching']['evidence'][0])

    def test_pawn_capture_explains_the_mate_two_moves_later(self):
        board = chess.Board('5rk1/1R3p1p/8/3p2p1/3P4/r3PN2/6PP/7K w - - 0 26')
        result = self.explain(0, 'Kg1', ['Ra1+', 'Rb1', 'Rxb1#'], classification='blunder',
                              board=board, move=board.parse_san('Nxg5'))
        self.assertIn('Ra1+ Rb1 Rxb1#', result['why_played'])
        self.assertIn('ends in checkmate', result['complete_why_played'])
        self.assertNotIn('Takes the pawn', result['why_played'])


if __name__ == '__main__':
    unittest.main()
