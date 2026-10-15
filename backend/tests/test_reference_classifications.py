"""Reference regressions use engine scores and legal lines, never a game lookup in the grader."""
import copy
import json
import unittest
from pathlib import Path

import chess

from backend.engine.classifier import classify_move
from backend.engine.explainer import generate_heuristic_explanation


class ReferenceClassificationTests(unittest.TestCase):
    def test_reference_categories_for_both_colors(self):
        cases = json.loads((Path(__file__).parent / 'data' / 'reference_classifications.json').read_text())
        for case in cases:
            for mirrored in (False, True):
                with self.subTest(move=case['san'], expected=case['expected'], mirrored=mirrored):
                    original = chess.Board(case['start_fen'])
                    board = original.mirror() if mirrored else original.copy()
                    def transform(uci):
                        move = chess.Move.from_uci(uci)
                        return chess.Move(chess.square_mirror(move.from_square), chess.square_mirror(move.to_square),
                                          promotion=move.promotion).uci() if mirrored else uci
                    for san in case['moves_before']:
                        move = original.parse_san(san)
                        board.push_uci(transform(move.uci()))
                        original.push(move)
                    move = chess.Move.from_uci(transform(original.parse_san(case['san']).uci()))
                    after = board.copy()
                    after.push(move)
                    inputs = copy.deepcopy(case['inputs'])
                    inputs['best_move_uci'] = transform(inputs['best_move_uci'])
                    for entry in inputs['top_moves']:
                        entry['move_uci'] = transform(entry['move_uci'])
                        entry['pv_uci'] = [transform(uci) for uci in entry['pv_uci']]
                    result = classify_move(board, after, move, **inputs)
                    self.assertEqual(result['classification'], case['expected'])

    def test_losing_sacrifice_cannot_become_brilliant(self):
        cases = json.loads((Path(__file__).parent / 'data' / 'reference_classifications.json').read_text())
        for case in cases:
            if case['expected'] != 'brilliant':
                continue
            board = chess.Board(case['start_fen'])
            for san in case['moves_before']:
                board.push_san(san)
            move = board.parse_san(case['san'])
            after = board.copy()
            after.push(move)
            inputs = copy.deepcopy(case['inputs'])
            inputs.update(played_cp=-400, best_cp=-300, played_win_pct=20, best_win_pct=25)
            self.assertNotEqual(classify_move(board, after, move, **inputs)['classification'], 'brilliant')

    def test_brilliant_feedback_explains_compensation_instead_of_scolding_the_offer(self):
        cases = json.loads((Path(__file__).parent / 'data' / 'reference_classifications.json').read_text())
        for case in cases:
            if case['expected'] != 'brilliant':
                continue
            board = chess.Board(case['start_fen'])
            for san in case['moves_before']:
                board.push_san(san)
            move = board.parse_san(case['san'])
            after = board.copy()
            after.push(move)
            inputs = case['inputs']
            grade = classify_move(board, after, move, **inputs)
            best = dict(inputs['top_moves'][0], move_san=board.san(chess.Move.from_uci(inputs['best_move_uci'])))
            played = next(entry for entry in inputs['top_moves'] if entry['move_uci'] == move.uci())
            line = played['pv_uci'][1:]
            reply = {'move_uci': line[0], 'pv_uci': line}
            explanation = generate_heuristic_explanation(board, after, move, best, {'best_move': reply},
                                                        'brilliant', sacrifice_info=grade['sacrifice'])
            self.assertTrue(explanation['why_played'].startswith('Offers your '))
            self.assertNotIn('Leaves the knight', explanation['why_played'])
            self.assertLessEqual(len(explanation['why_played'].split()), 30)
            if case['san'] == 'Nxd4':
                proof = board.copy()
                for san in explanation['teaching']['comparison_line']:
                    proof.push_san(san)
                self.assertTrue(proof.is_checkmate())

    def test_sound_novice_sacrifice_tolerates_a_small_search_score_shift(self):
        cases = json.loads((Path(__file__).parent / 'data' / 'reference_classifications.json').read_text())
        case = next(case for case in cases if case['san'] == 'Bf5')
        board = chess.Board(case['start_fen'])
        for san in case['moves_before']:
            board.push_san(san)
        move = board.parse_san(case['san'])
        after = board.copy()
        after.push(move)
        inputs = copy.deepcopy(case['inputs'])
        inputs.update(best_cp=631, played_cp=380, best_win_pct=91.1, played_win_pct=80.2)
        played = next(entry for entry in inputs['top_moves'] if entry['move_uci'] == move.uci())
        played.update(cp=380, win_percent=80.2)
        self.assertEqual(classify_move(board, after, move, **inputs)['classification'], 'brilliant')

    def test_invalid_or_unrelated_continuations_cannot_prove_a_sacrifice(self):
        from backend.engine.tactics import verify_tactical_followup
        cases = json.loads((Path(__file__).parent / 'data' / 'reference_classifications.json').read_text())
        case = next(case for case in cases if case['san'] == 'Bf5')
        board = chess.Board(case['start_fen'])
        for san in case['moves_before']:
            board.push_san(san)
        move = board.parse_san(case['san'])
        after = board.copy()
        after.push(move)
        grade = classify_move(board, after, move, **case['inputs'])
        played = next(entry for entry in case['inputs']['top_moves'] if entry['move_uci'] == move.uci())
        for line in ([case['inputs']['best_move_uci']], [move.uci(), 'bad'], [move.uci(), 'a1a8']):
            with self.subTest(line=line):
                candidate = dict(played, pv_uci=line, mate=1)
                self.assertFalse(verify_tactical_followup(board, after, move, grade['sacrifice'], candidate, 90, 500))
