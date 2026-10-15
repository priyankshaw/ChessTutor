"""Learner feedback regressions from PriyankShaw8 vs gGunn1."""
import unittest
from pathlib import Path

import chess
import chess.pgn

from backend.engine.explainer import generate_heuristic_explanation
from backend.engine.move_evidence import concise_effect, escape_attack, moved_pawn_defense
from backend.engine.purpose import complete_effect, prevention_purpose
from backend.engine.teaching import escape_comparison, legal_line, reply_purpose


class SlavFeedbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (Path(__file__).parent / 'data' / 'slav_time_win_review.pgn').open(encoding='utf-8') as source:
            cls.game = chess.pgn.read_game(source)
        cls.moves = list(cls.game.mainline_moves())

    def board_at(self, ply):
        board = self.game.board()
        for move in self.moves[:ply]:
            board.push(move)
        return board

    def explain(self, ply, best_san, reply_line, best_line=None):
        board = self.board_at(ply)
        move = self.moves[ply]
        after = board.copy()
        after.push(move)
        best = {'move_uci': board.parse_san(best_san).uci(), 'pv_san': best_line or [best_san]}
        reply = {'best_move': {'move_uci': after.parse_san(reply_line[0]).uci(), 'pv_san': reply_line}}
        return generate_heuristic_explanation(board, after, move, best, reply, 'mistake')

    def test_castling_compares_queen_pressure_instead_of_implying_a_free_pawn_loss(self):
        original = self.board_at(16)
        played = original.parse_san('O-O')
        after = original.copy()
        after.push(played)
        best_line = legal_line(original, {'pv_san': ['cxd5', 'cxd5', 'Qb3', 'Nd7', 'Nxd5']})
        reply_line = legal_line(after, {'pv_san': ['dxc4', 'Bxc4', 'Nd7', 'Bb3']})
        for mirrored in (False, True):
            with self.subTest(mirrored=mirrored):
                def transform(move):
                    return chess.Move(chess.square_mirror(move.from_square), chess.square_mirror(move.to_square)) if mirrored else move
                board = original.mirror() if mirrored else original.copy()
                move = transform(played)
                following = board.copy()
                following.push(move)
                result = generate_heuristic_explanation(board, following, move,
                    {'move_uci': transform(best_line[0]['move']).uci(), 'pv_uci': [transform(step['move']).uci() for step in best_line]},
                    {'best_move': {'move_uci': transform(reply_line[0]['move']).uci(), 'pv_uci': [transform(step['move']).uci() for step in reply_line]}}, 'inaccuracy')
                blocker, target, other = ('c5', 'd4', 'b2') if mirrored else ('c4', 'd5', 'b7')
                for field in ('why_played', 'complete_why_played'):
                    self.assertIn(f'Keeps {blocker} blocking', result[field])
                    self.assertIn(f"queen's attack on {target}", result[field])
                    self.assertIn('equal trade', result[field])
                    self.assertNotIn('under attack', result[field])
                    self.assertLessEqual(len(result[field].split()), 20)
                for field in ('why_best', 'complete_why_best'):
                    self.assertIn(f'Clears {blocker}', result[field])
                    self.assertIn(f'pawns on {target} and {other}', result[field])
                self.assertEqual(result['teaching']['theme'], 'Open pressure after an exchange')
                proof = board.copy()
                for san in result['teaching']['comparison_line']:
                    proof.push_san(san)
                for step in reply_line[:2]:
                    following.push(transform(step['move']))
                self.assertEqual([len(following.pieces(chess.PAWN, color)) for color in (chess.WHITE, chess.BLACK)], [7, 7])
                self.assertEqual(following.piece_at(chess.parse_square(blocker)), chess.Piece(chess.BISHOP, board.turn))

    def test_recapturable_pawn_is_not_a_safety_warning_when_the_best_line_is_short(self):
        result = self.explain(16, 'cxd5', ['dxc4', 'Bxc4'])
        self.assertNotIn('under attack', result['why_played'])
        self.assertNotEqual(result['teaching']['theme'], 'Resolve the attack')

    def test_pinned_bishop_is_not_promised_as_a_pawn_recapturer(self):
        board = chess.Board('4r2k/8/8/3p4/2P5/8/4B2P/4K3 w - - 0 1')
        move = board.parse_san('h3')
        after = board.copy()
        after.push(move)
        result = generate_heuristic_explanation(board, after, move,
            {'move_uci': board.parse_san('cxd5').uci(), 'pv_san': ['cxd5']},
            {'best_move': {'move_uci': after.parse_san('dxc4').uci(), 'pv_san': ['dxc4']}}, 'mistake')
        self.assertIn('pawn on c4 under attack', result['why_played'])
        self.assertNotIn('equal trade', result['why_played'])
        after.push_san('dxc4')
        self.assertNotIn(chess.Move.from_uci('e2c4'), after.legal_moves)

    def test_h6_does_not_append_the_alternative_card_to_the_trade_consequence(self):
        for alternative in ('Nbd7', 'Ne4'):
            with self.subTest(alternative=alternative):
                result = self.explain(9, alternative, ['Bxf6', 'exf6', 'Qb3'])
                for field in ('why_played', 'complete_why_played'):
                    self.assertEqual(result[field], 'Allows a bishop-for-knight trade on f6, leaving doubled pawns on f6 and f7.')
                    self.assertNotIn(result['why_best'], result[field])
                    self.assertNotIn('instead:', result[field])
                self.assertEqual([step['san'] for step in result['refutation_steps'][:2]], ['Bxf6', 'exf6'])

    def test_a4_promotes_a_passed_pawn_instead_of_narrating_a_bishop_trade(self):
        board = self.board_at(50)
        for mirrored in (False, True):
            with self.subTest(mirrored=mirrored):
                position = board.mirror() if mirrored else board
                move = position.parse_san('a5' if mirrored else 'a4')
                self.assertIsNone(prevention_purpose(position, move))
                for text in (concise_effect(position, move), complete_effect(position, move)['text']):
                    self.assertIn('passed a-pawn', text)
                    self.assertIn('promotion on a1' if mirrored else 'promotion on a8', text)
                    self.assertNotIn('bishop', text)
                    self.assertLessEqual(len(text.split()), 12)

    def test_bf5_names_the_undefended_pawn_and_retained_bishop(self):
        for mirrored in (False, True):
            before = self.board_at(5)
            if mirrored:
                before = before.mirror()
            move = before.parse_san('Bf4' if mirrored else 'Bf5')
            after = before.copy()
            after.push(move)
            best = before.parse_san('Nf3' if mirrored else 'Nf6')
            reply = 'Qb6' if mirrored else 'Qb3'
            result = generate_heuristic_explanation(before, after, move,
                {'move_uci': best.uci(), 'pv_san': [before.san(best), reply]},
                {'best_move': {'move_uci': after.parse_san(reply).uci(), 'pv_san': [reply]}}, 'inaccuracy')
            target = 'b2' if mirrored else 'b7'
            defender = 'c1' if mirrored else 'c8'
            for field in ['why_played', 'complete_why_played']:
                self.assertIn(f'pawn on {target} unprotected against {reply}', result[field])
                self.assertLessEqual(len(result[field].split()), 15)
            for field in ['why_best', 'complete_why_best']:
                self.assertIn(f'bishop on {defender} defending {target}', result[field])
                self.assertNotIn('undeveloped', result[field])

    def test_opened_queen_defence_is_not_described_as_already_existing(self):
        result = self.explain(56, 'Bf1', ['Qb2'])
        self.assertIn('queen on f3 defend b3', result['why_best'])
        self.assertNotIn('Keeps', result['why_best'])
        before = self.board_at(56)
        self.assertNotIn(chess.B3, before.attacks(chess.F3))
        before.push_san('Bf1')
        self.assertIn(chess.B3, before.attacks(chess.F3))

    def test_comparison_preserves_bishop_notation_and_brief_trade_context(self):
        before = chess.Board('6k1/4p3/5n2/6B1/8/8/7P/6K1 w - - 0 1')
        played = before.parse_san('h3')
        after = before.copy()
        after.push(played)
        result = generate_heuristic_explanation(before, after, played,
            {'move_uci': before.parse_san('Bxf6').uci(), 'pv_san': ['Bxf6', 'exf6']},
            {'best_move': {'move_uci': after.parse_san('e6').uci(), 'pv_san': ['e6']}}, 'inaccuracy')
        self.assertIn('Bxf6', result['why_played'])
        self.assertNotIn('bxf6', result['why_played'])
        self.assertIn('Trades your bishop for the knight on f6', result['why_best'])
        self.assertNotIn('exf6', result['complete_why_best'])
        self.assertEqual([step['san'] for step in result['best_steps']], ['Bxf6', 'exf6'])

    def test_b3_uses_the_real_a_pawn_defender_against_the_rook(self):
        for mirrored in (False, True):
            board = self.board_at(34)
            if mirrored:
                board = board.mirror()
            move = board.parse_san('b6' if mirrored else 'b3')
            text = complete_effect(board, move)['text']
            self.assertIn('pawn on b6' if mirrored else 'pawn on b3', text)
            self.assertIn('rook on b1' if mirrored else 'rook on b8', text)
            self.assertIn('pawn on a7' if mirrored else 'pawn on a2', text)
            self.assertNotIn('bishop', text)
            board.push(move)
            board.push_san('Rxb6' if mirrored else 'Rxb3')
            board.push_san('axb6' if mirrored else 'axb3')
            self.assertEqual(board.piece_at(move.to_square), chess.Piece(chess.PAWN, not mirrored))

    def test_pinned_a_pawn_cannot_be_claimed_as_the_b_pawn_defender(self):
        board = chess.Board('rr5k/8/8/8/8/8/PP6/K7 w - - 0 1')
        move = board.parse_san('b3')
        after = board.copy()
        after.push(move)
        self.assertIsNone(moved_pawn_defense(board, move, after))
        self.assertNotIn('Protects your pawn', complete_effect(board, move)['text'])
        after.push_san('Rxb3')
        self.assertNotIn(chess.Move.from_uci('a2b3'), after.legal_moves)

    def test_d5_chases_the_bishop_and_blocks_its_attack_on_the_queen(self):
        board = self.board_at(26)
        move = board.parse_san('d5')
        text = complete_effect(board, move)['text']
        self.assertIn('Chases the bishop on e6', text)
        self.assertIn('blocking its attack on your queen on b3', text)
        self.assertNotIn('promotion', text)
        self.assertIn(chess.B3, board.attacks(chess.E6))
        board.push(move)
        self.assertNotIn(chess.B3, board.attacks(chess.E6))
        board.turn = chess.WHITE
        self.assertIn(board.parse_san('dxe6'), board.legal_moves)

    def test_bishop_retreat_explains_the_knight_attack_it_escapes(self):
        result = self.explain(23, 'Bd8', ['Nxe7+', 'Qxe7', 'Rfe1'])
        self.assertIn('knight-for-bishop trade on e7, with check', result['why_played'])
        self.assertIn('knight on d5', result['complete_why_best'])
        self.assertIn('away', result['complete_why_best'])
        self.assertEqual([step['san'] for step in result['refutation_steps'][:2]], ['Nxe7+', 'Qxe7'])

    def test_knight_trade_names_the_following_pawn_capture(self):
        result = self.explain(29, 'Rc8', ['Nxc6', 'bxc6', 'Qxc6', 'Rfc8'])
        self.assertIn('knight trade on c6', result['why_played'])
        self.assertIn('queen can then take your pawn there', result['why_played'])
        self.assertLessEqual(len(result['complete_why_played'].split()), 26)
        replay = self.board_at(30)
        for step in result['refutation_steps'][:3]:
            replay.push_san(step['san'])
        self.assertEqual(replay.piece_at(chess.C6), chess.Piece(chess.QUEEN, chess.WHITE))

    def test_recapture_names_doubled_pawns_without_routine_notation(self):
        board = self.board_at(11)
        text = complete_effect(board, board.parse_san('exf6'))['text']
        self.assertEqual(text, 'Recaptures the bishop, leaving doubled pawns on f6 and f7.')
        board.push_san('exf6')
        self.assertEqual(board.piece_at(chess.F6), chess.Piece(chess.PAWN, chess.BLACK))
        self.assertEqual(board.piece_at(chess.F7), chess.Piece(chess.PAWN, chess.BLACK))

    def test_bishop_exchange_keeps_its_structural_lesson_in_complete_mode(self):
        board = self.board_at(10)
        move = board.parse_san('Bxf6')
        reply = {'move_uci': 'e7f6'}
        for text in (concise_effect(board, move, reply), complete_effect(board, move, reply_info=reply)['text']):
            self.assertIn("Black's doubled pawns on f6 and f7 cannot defend each other", text)
            self.assertNotIn('exf6', text)
            self.assertLessEqual(len(text.split()), 20)

    def test_rook_trade_keeps_the_recapture_in_the_expandable_line(self):
        result = self.explain(43, 'a5', ['Rxc8', 'Bxc8', 'Bxa6'])
        self.assertTrue(result['why_played'].startswith('Offers a rook trade on c8.'))
        self.assertNotIn(result['why_best'], result['why_played'])
        self.assertIn('away from the attacking bishop on e2', result['why_best'])
        self.assertEqual([step['san'] for step in result['refutation_steps'][:2]], ['Rxc8', 'Bxc8'])

    def test_pinned_attacker_does_not_invent_a_piece_escape(self):
        board = chess.Board('4k3/4n3/2B5/8/8/8/8/K3R3 w - - 0 1')
        move = board.parse_san('Bb5')
        after = board.copy()
        after.push(move)
        self.assertIsNone(escape_attack(board, move, after))

    def test_escape_comparison_does_not_repeat_the_retreat(self):
        before = chess.Board('6k1/7p/8/8/5n2/6P1/8/6K1 b - - 0 1')
        after = before.copy()
        after.push_san('h6')
        best = before.parse_san('Ng6')
        best_after = before.copy()
        best_after.push(best)
        result = escape_comparison(before, after, best_after, best)
        self.assertEqual(result['best'], 'Moves your knight away from the attacking pawn on g3.')
        self.assertIn('knight on f4', result['played'])
        self.assertLessEqual(len(result['best'].split()), 12)

    def test_mixed_piece_trade_does_not_claim_a_same_piece_exchange(self):
        board = chess.Board('2q3k1/8/8/1n6/8/2B5/P2P4/6K1 w - - 0 1')
        board.push_san('a3')
        replies = legal_line(board, {'pv_san': ['Nxc3', 'dxc3', 'Qxc3']})
        self.assertEqual(len(replies), 3)
        self.assertEqual(reply_purpose(board, replies), 'Allows a knight-for-bishop trade on c3; the queen can then take your pawn there.')

    def test_unequal_trade_keeps_the_material_cost_without_repeating_notation(self):
        board = chess.Board('5rk1/8/4N3/8/8/8/P7/R5K1 w - - 0 1')
        replies = legal_line(board, {'pv_san': ['Nxf8', 'Kxf8']})
        self.assertEqual(len(replies), 2)
        text = reply_purpose(board, replies)
        self.assertEqual(text, 'Allows your rook on f8 to be traded for a knight.')
        self.assertNotIn('Nxf8', text)
        self.assertNotIn('free', text)


if __name__ == '__main__':
    unittest.main()
