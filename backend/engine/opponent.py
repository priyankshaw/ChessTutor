"""Dedicated, serialized Stockfish opponent; analysis strength stays untouched."""
import os
import threading

import chess
import chess.engine

from .stockfish_manager import ensure_stockfish


LEVELS = ("1800", "2000", "2200", "2500", "max")


def replay_game(start_fen: str, moves: list[str]) -> chess.Board:
    board = chess.Board(start_fen)
    if not board.is_valid():
        raise ValueError("Invalid starting position.")
    for index, uci in enumerate(moves):
        move = chess.Move.from_uci(uci)
        if move not in board.legal_moves:
            raise ValueError(f"Illegal move at ply {index + 1}: {uci}")
        if game_outcome(board) is not None:
            raise ValueError("Moves cannot continue after the game ends.")
        board.push(move)
    return board


def game_outcome(board: chess.Board):
    # Match the UI: automatically claim draws once reached, never one move early.
    outcome = board.outcome()
    if outcome is None and board.is_repetition(3):
        outcome = chess.Outcome(chess.Termination.THREEFOLD_REPETITION, None)
    if outcome is None and board.is_fifty_moves():
        outcome = chess.Outcome(chess.Termination.FIFTY_MOVES, None)
    return outcome


class StockfishOpponent:
    def __init__(self):
        self.engine = None
        self.lock = threading.Lock()

    def _start(self):
        if self.engine is None:
            path = ensure_stockfish()
            if not path:
                raise RuntimeError("Stockfish is unavailable. Install the engine before playing.")
            engine = chess.engine.SimpleEngine.popen_uci(path, timeout=45)
            try:
                engine.configure({
                    "Threads": max(1, min(8, (os.cpu_count() or 2) - 2)),
                    "Hash": 256,
                })
            except Exception:
                engine.quit()
                raise
            self.engine = engine

    def choose_move(self, board: chess.Board, level: str, think_time: float, game_id: str):
        if level not in LEVELS:
            raise ValueError("Unsupported opponent level.")
        outcome = game_outcome(board)
        if outcome:
            return {"move_uci": None, "fen_after": board.fen(), "result": outcome.result(),
                    "termination": outcome.termination.name.lower(), "is_game_over": True}
        with self.lock:
            try:
                self._start()
                options = {"UCI_LimitStrength": level != "max", "Skill Level": 20}
                if level != "max":
                    elo = int(level)
                    option = self.engine.options["UCI_Elo"]
                    if not option.min <= elo <= option.max:
                        raise RuntimeError(f"This Stockfish build does not support Elo {elo}.")
                    options["UCI_Elo"] = elo
                self.engine.configure(options)
                limit = chess.engine.Limit(time=think_time)
                if level == "max":
                    # No book, randomness, or strength reduction: use PV #1 directly.
                    info = self.engine.analyse(board, limit, multipv=1, game=game_id)[0]
                    pv = info.get("pv", [])
                    move = pv[0] if pv else None
                    depth = info.get("depth")
                else:
                    move = self.engine.play(board, limit, game=game_id).move
                    depth = None
                if move is None or move not in board.legal_moves:
                    raise RuntimeError("Stockfish returned no legal move. Please retry.")
            except (chess.engine.EngineTerminatedError, chess.engine.EngineError, TimeoutError):
                self._close_engine()
                raise RuntimeError("Stockfish stopped responding. Please retry.") from None
        san = board.san(move)
        after = board.copy()
        after.push(move)
        outcome = game_outcome(after)
        return {
            "move_uci": move.uci(), "san": san, "fen_before": board.fen(),
            "fen_after": after.fen(), "level": level, "depth": depth,
            "rank": 1 if level == "max" else None,
            "is_game_over": outcome is not None,
            "result": outcome.result() if outcome else "*",
            "termination": outcome.termination.name.lower() if outcome else None,
        }

    def _close_engine(self):
        if self.engine:
            try:
                self.engine.quit()
            except Exception:
                pass
            self.engine = None

    def close(self):
        with self.lock:
            self._close_engine()
