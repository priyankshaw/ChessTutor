"""The review engine must finish each search before receiving another command."""
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from unittest.mock import Mock, patch

import chess
import chess.engine

from backend.engine.evaluator import StockfishEvaluator


class SerialEngine:
    def __init__(self):
        self.active = 0
        self.maximum_active = 0
        self.calls = 0
        self.guard = threading.Lock()
        self.search_started = threading.Event()
        self.release_search = threading.Event()
        self.closed = False

    @contextmanager
    def analysis(self, board, *args, **options):
        with self.guard:
            self.active += 1
            self.maximum_active = max(self.maximum_active, self.active)
            self.calls += 1
        try:
            self.search_started.set()
            if not self.release_search.wait(2):
                raise RuntimeError('Test did not release the search')
            time.sleep(0.01)
            yield iter([{'depth': 12, 'multipv': 1,
                         'score': chess.engine.PovScore(chess.engine.Cp(25), board.turn),
                         'pv': [next(iter(board.legal_moves))]}])
        finally:
            with self.guard:
                self.active -= 1

    def quit(self):
        if self.active:
            raise AssertionError('Engine closed during a search')
        self.closed = True


class EngineConcurrencyTests(unittest.TestCase):
    def test_configuration_failure_closes_the_partial_engine(self):
        engine = Mock()
        engine.configure.side_effect = RuntimeError('Configuration failed')
        with patch('backend.engine.evaluator.chess.engine.SimpleEngine.popen_uci', return_value=engine), patch('traceback.print_exc'):
            evaluator = StockfishEvaluator(stockfish_path='fixture')
        self.assertIsNone(evaluator.engine)
        engine.quit.assert_called_once()

    def evaluator(self):
        with patch.object(StockfishEvaluator, '_init_engine'):
            evaluator = StockfishEvaluator(stockfish_path='fixture')
        evaluator.engine = SerialEngine()
        return evaluator

    def test_overlapping_requests_all_finish_without_overlapping_commands(self):
        evaluator = self.evaluator()
        engine = evaluator.engine
        ready = threading.Barrier(4)

        def search():
            ready.wait(timeout=2)
            return evaluator.evaluate_position(chess.Board(), multipv=1)

        with ThreadPoolExecutor(max_workers=4) as workers:
            futures = [workers.submit(search) for _ in range(4)]
            self.assertTrue(engine.search_started.wait(2))
            time.sleep(0.03)
            engine.release_search.set()
            results = [future.result(timeout=2) for future in futures]
        self.assertEqual(engine.calls, 4)
        self.assertEqual(engine.maximum_active, 1)
        self.assertEqual([result['eval_cp'] for result in results], [25] * 4)

    def test_close_waits_for_search_to_finish(self):
        evaluator = self.evaluator()
        engine = evaluator.engine
        with ThreadPoolExecutor(max_workers=2) as workers:
            search = workers.submit(evaluator.evaluate_position, chess.Board(), multipv=1)
            self.assertTrue(engine.search_started.wait(2))
            close = workers.submit(evaluator.close)
            time.sleep(0.03)
            self.assertFalse(engine.closed)
            engine.release_search.set()
            self.assertEqual(search.result(timeout=2)['eval_cp'], 25)
            close.result(timeout=2)
        self.assertTrue(engine.closed)
        self.assertIsNone(evaluator.engine)


if __name__ == '__main__':
    unittest.main()
