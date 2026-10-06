"""Run: python -m unittest backend.tests.test_opponent -v"""
import unittest

import chess
from fastapi.testclient import TestClient

from backend.engine.opponent import StockfishOpponent, game_outcome, replay_game
from backend.main import app


class OpponentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.opponent = StockfishOpponent()

    @classmethod
    def tearDownClass(cls):
        cls.opponent.close()

    def test_all_levels_play_legal_replies(self):
        board = replay_game(chess.STARTING_FEN, ["e2e4"])
        for level in ("1800", "2000", "2200", "2500", "max"):
            with self.subTest(level=level):
                reply = self.opponent.choose_move(board, level, 0.1, f"legal-{level}")
                move = chess.Move.from_uci(reply["move_uci"])
                self.assertIn(move, board.legal_moves)
                after = board.copy()
                after.push(move)
                self.assertEqual(reply["fen_after"], after.fen())
                self.assertEqual(board.peek().uci(), "e2e4")

    def test_maximum_after_limited_game_finds_mate(self):
        self.opponent.choose_move(chess.Board(), "1800", 0.1, "limited")
        board = chess.Board("6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1")
        reply = self.opponent.choose_move(board, "max", 0.2, "maximum")
        self.assertEqual(reply["move_uci"], "d1d8")
        self.assertEqual(reply["rank"], 1)
        self.assertTrue(reply["is_game_over"])
        self.assertEqual(reply["result"], "1-0")

    def test_repetition_preserves_history(self):
        moves = ["g1f3", "g8f6", "f3g1", "f6g8"] * 2
        board = replay_game(chess.STARTING_FEN, moves)
        self.assertEqual(game_outcome(board).result(), "1/2-1/2")
        reply = self.opponent.choose_move(board, "max", 0.1, "draw")
        self.assertIsNone(reply["move_uci"])
        self.assertEqual(reply["termination"], "threefold_repetition")
        with self.assertRaises(ValueError):
            replay_game(chess.STARTING_FEN, moves + ["e2e4"])

    def test_draw_not_claimed_one_move_early(self):
        moves = ["g1f3", "g8f6", "f3g1", "f6g8", "g1f3", "g8f6", "f3g1"]
        board = replay_game(chess.STARTING_FEN, moves)
        self.assertTrue(board.can_claim_threefold_repetition())
        self.assertIsNone(game_outcome(board))

    def test_special_moves_and_invalid_positions(self):
        castle = replay_game(chess.STARTING_FEN, ["e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "g8f6", "e1g1"])
        self.assertEqual(castle.piece_at(chess.F1).piece_type, chess.ROOK)
        en_passant = replay_game(chess.STARTING_FEN, ["e2e4", "a7a6", "e4e5", "d7d5", "e5d6"])
        self.assertIsNone(en_passant.piece_at(chess.D5))
        promoted = replay_game("7k/P7/8/8/8/8/8/7K w - - 0 1", ["a7a8n"])
        self.assertEqual(promoted.piece_at(chess.A8).piece_type, chess.KNIGHT)
        for fen, moves in [(chess.STARTING_FEN, ["e2e5"]), ("8/8/8/8/8/8/8/8 w - - 0 1", [])]:
            with self.assertRaises(ValueError):
                replay_game(fen, moves)

    def test_api_validation_and_real_reply(self):
        with TestClient(app) as client:
            request = {"game_id": "api-test", "moves": ["e2e4"], "level": "2000", "think_time": 0.1}
            reply = client.post("/api/play/move", json=request)
            self.assertEqual(reply.status_code, 200, reply.text)
            self.assertIn(chess.Move.from_uci(reply.json()["move_uci"]), replay_game(chess.STARTING_FEN, ["e2e4"]).legal_moves)
            self.assertEqual(client.post("/api/play/move", json={**request, "moves": ["e2e5"]}).status_code, 400)
            self.assertEqual(client.post("/api/play/move", json={**request, "level": "1500"}).status_code, 422)
            self.assertEqual(client.post("/api/play/move", json={**request, "think_time": 31}).status_code, 422)


if __name__ == "__main__":
    unittest.main()
