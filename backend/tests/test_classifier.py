import unittest
from pathlib import Path
from unittest.mock import patch

import chess
import chess.pgn

from backend.engine.classifier import classify_move, loses_moved_piece, calculate_move_accuracy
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

    def test_early_slav_bishop_move_is_a_modest_error_for_both_colours(self):
        before = chess.Board()
        for san in ['d4', 'd5', 'c4', 'c6', 'Nc3']:
            before.push_san(san)
        for mirrored in (False, True):
            position = before.mirror() if mirrored else before
            result = self.classify(position, 'Bf4' if mirrored else 'Bf5',
                                   'Nf3' if mirrored else 'Nf6', -25, -132)
            self.assertEqual(result['classification'], 'inaccuracy')
            self.assertEqual(result['cp_loss'], 107)

    def test_larger_positional_loss_remains_a_mistake(self):
        before = chess.Board()
        result = self.classify(before, 'a3', 'Nf3', 0, -160)
        self.assertEqual(result['classification'], 'mistake')

    def test_engine_top_move_cannot_be_demoted_by_search_noise(self):
        before = chess.Board()
        result = self.classify(before, 'Nf3', 'Nf3', 0, -350)
        self.assertEqual(result['classification'], 'best')

    def test_large_cp_loss_in_a_still_winning_or_lost_position_is_not_a_blunder(self):
        for best_cp, played_cp in [(1200, 800), (-800, -1200), (10000, 900), (-900, -10000)]:
            with self.subTest(best_cp=best_cp, played_cp=played_cp):
                result = self.classify(chess.Board(), 'a3', 'Nf3', best_cp, played_cp)
                self.assertIn(result['classification'], ('excellent', 'good'))
                self.assertGreater(result['cp_loss'], 250)

    def test_further_positional_decline_from_a_bad_position_is_a_mistake(self):
        before = chess.Board()
        for san in ['d4', 'Nf6', 'Nc3', 'd5', 'Bf4', 'c5', 'e3', 'cxd4',
                    'exd4', 'Bg4', 'Be2', 'Bxe2', 'Qxe2', 'Nc6', 'Nb5']:
            before.push_san(san)
        for mirrored in (False, True):
            board = before.mirror() if mirrored else before
            with self.subTest(mirrored=mirrored):
                result = self.classify(board, 'Rc1' if mirrored else 'Rc8',
                                       'e4' if mirrored else 'e5', -137, -439)
                self.assertEqual(result['classification'], 'mistake')
                self.assertGreaterEqual(result['win_loss'], 20)

    def test_reported_bishop_check_keeps_a_winning_advantage_near_blunder_cutoff(self):
        with (Path(__file__).parent / 'data' / 'king_walk_review.pgn').open() as source:
            game = chess.pgn.read_game(source)
        before = game.board()
        for move in list(game.mainline_moves())[:16]:
            before.push(move)
        for best_cp, played_cp in [(666, 292), (678, 262), (700, 250)]:
            for mirrored in (False, True):
                board = before.mirror() if mirrored else before
                with self.subTest(best_cp=best_cp, played_cp=played_cp, mirrored=mirrored):
                    result = self.classify(board, 'Bb4+' if mirrored else 'Bb5+',
                                           'Nf6' if mirrored else 'Nf3', best_cp, played_cp)
                    self.assertEqual(result['classification'], 'mistake')

    def test_equal_piece_trade_is_not_a_missed_material_win(self):
        before = chess.Board('6k1/8/3p4/4b3/8/2B5/8/6K1 w - - 0 1')
        result = self.classify(before, 'Kf2', 'Bxe5', 0, -180)
        self.assertEqual(result['classification'], 'mistake')

    def test_small_score_loss_stays_good_for_both_colours(self):
        for board, san, best in [(chess.Board(), 'a3', 'Nf3'), (chess.Board().mirror(), 'a6', 'Nf6')]:
            result = self.classify(board, san, best, 50, 0)
            self.assertEqual(result['classification'], 'good')

    def test_accuracy_follows_loss_instead_of_label_or_raw_centipawns(self):
        scores = [calculate_move_accuracy(loss, classification='good') for loss in (0, 1, 5, 15, 30)]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertEqual(scores[0], 100.0)
        self.assertGreater(calculate_move_accuracy(1, 1000, 'excellent'), 95)
        self.assertEqual(calculate_move_accuracy(5, 50, 'good'), calculate_move_accuracy(5, 500, 'inaccuracy'))

    def test_mate_severity_depends_on_whether_the_position_was_already_lost(self):
        before = chess.Board()
        move = before.parse_san('a3')
        after = before.copy()
        after.push(move)
        for best_mate, best_cp, expected in [(None, 0, 'blunder'), (None, -500, 'blunder'),
                                            (None, -1000, 'good'), (-5, -10000, 'excellent')]:
            result = classify_move(before, after, move, 'g1f3', [{'mate': best_mate}],
                                   cp_to_win_percent(-10000, -1), cp_to_win_percent(best_cp, best_mate),
                                   -10000, best_cp, played_mate=-1)
            self.assertEqual(result['classification'], expected)

    def test_distant_mate_in_a_bad_position_does_not_create_another_blunder(self):
        before = chess.Board()
        move = before.parse_san('a3')
        after = before.copy()
        after.push(move)
        for best_cp, mate, expected in [(-756, -10, 'mistake'), (-250, -10, 'mistake'),
                                        (-756, -2, 'blunder'), (0, -10, 'blunder')]:
            with self.subTest(best_cp=best_cp, mate=mate):
                result = classify_move(before, after, move, 'g1f3', [{'mate': None}],
                                       0, cp_to_win_percent(best_cp, None), -10000, best_cp,
                                       played_mate=mate, player_elo=775)
                self.assertEqual(result['classification'], expected)

    def test_published_probability_loss_boundaries(self):
        before = chess.Board()
        move = before.parse_san('a3')
        after = before.copy()
        after.push(move)
        for loss, expected in [(2, 'excellent'), (2.01, 'good'), (5, 'good'),
                               (5.01, 'inaccuracy'), (9.99, 'inaccuracy'),
                               (10, 'mistake'), (19.99, 'mistake'), (20, 'blunder')]:
            with self.subTest(loss=loss):
                result = classify_move(before, after, move, 'g1f3', [], 60-loss, 60, 99, 100)
                self.assertEqual(result['classification'], expected)

    def test_equal_engine_score_is_best_but_rounded_probability_tie_is_not(self):
        result = self.classify(chess.Board(), 'a3', 'Nf3', 100, 100)
        self.assertEqual(result['classification'], 'best')
        result = self.classify(chess.Board(), 'a3', 'Nf3', 1200, 1199)
        self.assertEqual(result['classification'], 'excellent')

    def test_great_requires_critical_global_alternative_not_large_cp_gap(self):
        before = chess.Board()
        move = before.parse_san('Nf3')
        after = before.copy()
        after.push(move)
        for best_win, second_win, full, expected in [(99, 95, True, 'best'),
                                                    (90, 75, True, 'best'),
                                                    (75, 45, True, 'great'),
                                                    (30, 0, True, 'best'),
                                                    (75, 45, False, 'best')]:
            with self.subTest(best_win=best_win, second_win=second_win, full=full):
                top = [{'move_uci': 'g1f3', 'is_full_search': full},
                       {'move_uci': 'a2a3', 'win_percent': second_win, 'cp': 0, 'is_full_search': full}]
                result = classify_move(before, after, move, 'g1f3', top, best_win, best_win, 1200, 1200)
                self.assertEqual(result['classification'], expected)

    def test_great_requires_runner_up_to_fail_the_same_rating_adjusted_good_cutoff(self):
        before = chess.Board()
        move = before.parse_san('Nf3')
        after = before.copy()
        after.push(move)
        for rating, second_cp, full, recapture, expected in [
            (800, 120, True, False, 'best'),
            (2200, 120, True, False, 'great'),
            (800, -100, True, False, 'great'),
            (2200, -100, False, False, 'best'),
            (2200, -100, True, True, 'best'),
        ]:
            with self.subTest(rating=rating, second_cp=second_cp, full=full, recapture=recapture):
                top = [{'move_uci': move.uci(), 'cp': 220, 'mate': None,
                        'win_percent': 70, 'is_full_search': True},
                       {'move_uci': 'a2a3', 'cp': second_cp, 'mate': None,
                        'win_percent': 60 if second_cp == 120 else 40, 'is_full_search': full}]
                result = classify_move(before, after, move, move.uci(), top,
                                       top[0]['win_percent'], top[0]['win_percent'], 220, 220,
                                       player_elo=rating, is_recapture_move=recapture)
                self.assertEqual(result['classification'], expected)

    def test_great_cannot_assume_an_untagged_pair_is_a_global_ranking(self):
        before = chess.Board()
        move = before.parse_san('Nf3')
        after = before.copy()
        after.push(move)
        top = [{'move_uci': move.uci(), 'cp': 300, 'win_percent': 75},
               {'move_uci': 'a2a3', 'cp': 0, 'win_percent': 50}]
        result = classify_move(before, after, move, move.uci(), top, 75, 75, 300, 300)
        self.assertEqual(result['classification'], 'best')

    def test_miss_needs_opponents_error_and_a_lost_winning_opportunity(self):
        before = chess.Board()
        move = before.parse_san('a3')
        after = before.copy()
        after.push(move)
        for previous_error, played_win, expected in [(False, 50, 'blunder'),
                                                    (True, 50, 'miss'), (True, 60, 'mistake')]:
            result = classify_move(before, after, move, 'g1f3', [], played_win, 70, 0, 200,
                                   prev_was_opponent_blunder=previous_error)
            self.assertEqual(result['classification'], expected)

    def test_brilliant_verification_uses_played_moves_pv(self):
        before = chess.Board()
        move = before.parse_san('a3')
        after = before.copy()
        after.push(move)
        best = {'move_uci': 'g1f3', 'win_percent': 75, 'pv_uci': ['g1f3']}
        played = {'move_uci': 'a2a3', 'win_percent': 74, 'pv_uci': ['a2a3']}
        with patch('backend.engine.classifier.detect_sacrifice', return_value={'type': 'piece_sacrifice'}), \
             patch('backend.engine.classifier.verify_tactical_followup', return_value=True) as verify:
            result = classify_move(before, after, move, 'g1f3', [best, played], 74, 75, 290, 300)
        self.assertEqual(result['classification'], 'brilliant')
        self.assertIs(verify.call_args.args[3], played)

    def test_mating_when_other_moves_also_win_is_best(self):
        before = chess.Board('7k/5K2/6Q1/8/8/8/8/8 w - - 0 1')
        move = before.parse_san('Qg7#')
        after = before.copy()
        after.push(move)
        result = classify_move(before, after, move, move.uci(),
                               [{'move_uci': move.uci()}, {'win_percent': 100}],
                               100, 100, 10000, 10000, played_mate=0)
        self.assertEqual(result['classification'], 'best')
        self.assertEqual(cp_to_win_percent(-10000, -8), 0)
        self.assertEqual(cp_to_win_percent(10000, 8), 100)

    def test_reported_king_walk_has_two_mates_so_final_move_is_not_great(self):
        with (Path(__file__).parent / 'data' / 'king_walk_review.pgn').open() as source:
            game = chess.pgn.read_game(source)
        before = game.end().parent.board()
        mates = []
        for move in before.legal_moves:
            after = before.copy()
            after.push(move)
            if after.is_checkmate():
                mates.append(before.san(move))
        self.assertCountEqual(mates, ['Bf4#', 'Qe5#'])

    def test_rating_calibration_does_not_jump_at_a_rating_boundary(self):
        before = chess.Board()
        move = before.parse_san('a3')
        after = before.copy()
        after.push(move)
        losses = []
        for rating in (1499, 1500):
            grade = classify_move(before, after, move, 'g1f3', [], 30, 50, -250, 0, player_elo=rating)
            losses.append(grade['grading_loss'])
        self.assertLess(abs(losses[0] - losses[1]), 0.1)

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
