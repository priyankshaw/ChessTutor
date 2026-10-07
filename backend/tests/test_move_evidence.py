import unittest
from pathlib import Path

import chess
import chess.pgn

from backend.engine.explainer import generate_heuristic_explanation
from backend.engine.move_evidence import concrete_explanation, defense_changes, explain_line, guards, move_facts


class MoveEvidenceTests(unittest.TestCase):
    def setUp(self):
        with (Path(__file__).parent / 'data' / 'ai_review.pgn').open() as source:
            game = chess.pgn.read_game(source)
        self.board = game.board()
        for move in list(game.mainline_moves())[:54]:
            self.board.push(move)
        self.best = {'move_uci': 'e1c1', 'move_san': 'Rc1', 'pv_san': ['Rc1', 'Bb5', 'Ra1', 'a5']}
        self.reply = {'move_uci': 'd5d4', 'move_san': 'Qxd4', 'pv_san': ['Qxd4', 'Ne4', 'Bg6', 'Qb2']}

    def test_nd2_names_lost_guard_and_queen_shield(self):
        result = concrete_explanation(self.board, self.board.parse_san('Nd2'), self.best, self.reply)
        text = ' '.join(fact['text'] for fact in result['played_facts'])
        for phrase in ('knight on f3', 'pawn on d4', 'queen on d5', 'pawn on c3', 'rook on c8', 'queen on c2'):
            self.assertIn(phrase, text)
        self.assertIn('moving this guard off that line exposes the queen', text)
        self.assertNotIn('loses your queen', text)
        self.assertEqual(result['why_played'], "Removes the knight's defence of d4; Qxd4 captures that pawn.")
        self.assertLessEqual(len(result['why_played'].split()), 20)

    def test_rc1_defends_queen_not_pawn_through_blocker(self):
        result = concrete_explanation(self.board, self.board.parse_san('Nd2'), self.best, self.reply)
        text = ' '.join(fact['text'] for fact in result['best_facts'])
        self.assertIn("rook on c1 now defends White's queen on c2", text)
        self.assertIn("knight on f3 defending White's pawn on d4", text)
        self.assertEqual(result['why_best'], 'Keeps the knight defending d4 and backs the queen on c2.')
        self.assertFalse(any(fact['kind'] == 'new_defense' and 'c3' in fact['squares'] for fact in result['best_facts']))
        step = next(step for step in result['best_steps'] if step['san'] == 'Ra1')
        self.assertIn('pawn on a6', step['text'])

    def test_every_classification_uses_concrete_text(self):
        move = self.board.parse_san('Nd2')
        after = self.board.copy()
        after.push(move)
        for classification in ('best', 'excellent', 'good', 'inaccuracy', 'mistake', 'miss', 'blunder'):
            result = generate_heuristic_explanation(self.board, after, move, self.best, {'best_move': self.reply}, classification)
            combined = result['why_played'] + result['why_best']
            self.assertNotIn('defends critical squares', combined)
            self.assertNotIn('concedes the initiative', combined)
            self.assertNotIn('piece coordination', combined)
            self.assertIn('d4', combined)

    def test_invalid_pv_is_not_explained_as_legal(self):
        steps = explain_line(self.board, {'pv_san': ['Rc1', 'Qh1#', 'Ra1']})
        self.assertEqual(len(steps), 1)
        self.assertEqual(steps[0]['san'], 'Rc1')

    def test_opening_development_omits_routine_defence_lists(self):
        board = chess.Board()
        board.push_san('d4')
        board.push_san('d5')
        board.push_san('c4')
        board.push_san('e6')
        result = concrete_explanation(board, board.parse_san('Nc3'), None, None)
        self.assertEqual(result['why_played'], 'Develops the knight and pressures d5.')
        self.assertNotIn('queen', result['why_played'])
        self.assertNotIn('e2', result['why_played'])

    def test_mate_and_check_take_priority(self):
        board = chess.Board()
        for san in ['f3', 'e5', 'g4']:
            board.push_san(san)
        self.assertEqual(concrete_explanation(board, board.parse_san('Qh4#'), None, None)['why_played'], 'Delivers checkmate.')
        board = chess.Board()
        for san in ['f3', 'e5']:
            board.push_san(san)
        result = concrete_explanation(board, board.parse_san('g4'), None, {'move_uci': 'd8h4'})
        self.assertEqual(result['why_played'], 'Allows Qh4#: checkmate.')

    def test_absolute_pin_does_not_count_as_usable_guard(self):
        board = chess.Board('k3r3/8/8/8/8/8/1P2R3/4K3 w - - 0 1')
        self.assertIn(chess.E2, board.attackers(chess.WHITE, chess.B2))
        self.assertNotIn(chess.E2, guards(board, chess.WHITE, chess.B2))

    def test_relocated_guard_is_not_reported_as_lost(self):
        before = chess.Board('7k/8/8/8/8/8/8/N3R2K w - - 0 1')
        after = before.copy()
        after.push_san('Rc1')
        self.assertFalse(any(change['square'] == chess.A1 for change in defense_changes(before, after, chess.WHITE)))

    def test_castling_en_passant_and_underpromotion_names(self):
        board = chess.Board()
        for san in ['e4', 'e5', 'Nf3', 'Nc6', 'Bc4', 'Nf6']:
            board.push_san(san)
        text = ' '.join(fact['text'] for fact in move_facts(board, board.parse_san('O-O')))
        self.assertIn('king from e1 to g1 and rook from h1 to f1', text)
        board = chess.Board()
        for san in ['e4', 'a6', 'e5', 'd5']:
            board.push_san(san)
        text = ' '.join(fact['text'] for fact in move_facts(board, board.parse_san('exd6')))
        self.assertIn('pawn on d5 en passant', text)
        board = chess.Board('7k/P7/8/8/8/8/8/7K w - - 0 1')
        text = ' '.join(fact['text'] for fact in move_facts(board, board.parse_san('a8=N')))
        self.assertIn('promotes to a knight on a8', text)


if __name__ == '__main__':
    unittest.main()
