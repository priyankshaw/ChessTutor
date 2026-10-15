import chess
import chess.engine
import math
import logging
import threading
from typing import Optional, Dict, Any
from .stockfish_manager import ensure_stockfish

logger = logging.getLogger(__name__)

def cp_to_win_percent(cp: Optional[int], mate: Optional[int]) -> float:
    """Human winning-chance estimate; not Chess.com's proprietary rating model."""
    if mate is not None:
        if mate > 0:
            return 100.0
        elif mate < 0:
            return 0.0
        # mate == 0: checkmate delivered or suffered
        return 0.0 if (cp is not None and cp < 0) else 100.0
    if cp is None:
        return 50.0
    # shortcut: rating-independent sigmoid, replace when a validated rating model is available.
    try:
        val = 50.0 + 50.0 * (2.0 / (1.0 + math.exp(-0.00368208 * cp)) - 1.0)
        return round(max(0.0, min(100.0, val)), 1)
    except OverflowError:
        return 100.0 if cp > 0 else 0.0


def compare_played_move(evaluator, board, move, before, after, depth):
    """Compare candidates at the same root; keep the opponent's PV for coaching."""
    ranked = next((entry for entry in before.get('top_moves', [])
                   if entry.get('move_uci') == move.uci()), None)
    following = board.copy()
    following.push(move)
    if ranked is None and not following.is_game_over():
        candidates = [chess.Move.from_uci(before['best_move']['move_uci']), move]
        comparison = evaluator.evaluate_position(board, depth=depth, multipv=2, root_moves=candidates)
        ranked = next((entry for entry in comparison.get('top_moves', [])
                       if entry.get('move_uci') == move.uci()), None)
        if ranked is not None:
            before = comparison
    # A terminal result or newly found mate overrides an older finite score.
    mate = after.get('eval_mate')
    if ranked is None or following.is_game_over() or (mate is not None and ranked.get('mate') is None):
        cp = after.get('eval_cp')
        ranked = {'cp': -cp if cp is not None else None,
                  'mate': -mate if mate is not None else None,
                  'win_percent': round(100.0 - after['win_percent'], 1)}
    return before, ranked


class StockfishEvaluator:
    def __init__(self, stockfish_path: Optional[str] = None):
        self.lock = threading.RLock()
        self.path = stockfish_path or ensure_stockfish()
        self.engine: Optional[chess.engine.SimpleEngine] = None
        self._init_engine()

    def _init_engine(self):
        with self.lock:
            self._start_engine()

    def _start_engine(self):
        if self.path and not self.engine:
            try:
                import sys
                import asyncio
                if sys.platform == "win32":
                    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
                engine = chess.engine.SimpleEngine.popen_uci(self.path)
                import os
                num_threads = max(4, min(14, (os.cpu_count() or 4) - 2))
                try:
                    engine.configure({
                        "Threads": num_threads,
                        "Hash": 512,
                        "UCI_ShowWDL": True
                    })
                except Exception:
                    engine.quit()
                    raise
                self.engine = engine
                logger.info(f"Stockfish 19 NNUE engine initialized with {num_threads} threads, 512MB Hash, and WDL support.")
            except Exception as e:
                import traceback
                traceback.print_exc()
                logger.error(f"Failed to start Stockfish: {repr(e)}")
                self.engine = None

    def evaluate_position(self, board: chess.Board, depth: int = 14, multipv: int = 2,
                          root_moves=None) -> Dict[str, Any]:
        # New python-chess commands cancel active searches, even across threads.
        with self.lock:
            return self._evaluate_position(board, depth, multipv, root_moves)

    def _evaluate_position(self, board: chess.Board, depth: int = 14, multipv: int = 2,
                          root_moves=None) -> Dict[str, Any]:
        """
        Multi-PV Stockfish evaluation with estimated human winning chances.
        Optimized with depth and safety time cap to prevent engine stalls.
        """
        # Checkmate fast path
        if board.is_checkmate():
            # Side whose turn it is has zero legal moves and is in check (lost)
            is_white_lost = (board.turn == chess.WHITE)
            white_cp = -10000 if is_white_lost else 10000
            white_win_pct = 0.0 if is_white_lost else 100.0
            return {
                "best_move": None,
                "top_moves": [],
                "eval_cp": -10000,
                "eval_mate": 0,
                "win_percent": 0.0,
                "white_cp": white_cp,
                "white_mate": 0,
                "white_win_percent": white_win_pct
            }

        if board.is_game_over():
            return {'best_move': None, 'top_moves': [], 'eval_cp': 0, 'eval_mate': None,
                    'win_percent': 50.0, 'white_cp': 0, 'white_mate': None,
                    'white_win_percent': 50.0}

        if not self.engine:
            self._init_engine()
        if not self.engine:
            raise RuntimeError('Stockfish is unavailable. Restart the app before reviewing this game.')

        try:
            effective_depth = max(10, min(depth, 22))
            effective_multipv = max(1, min(multipv, 2))
            limit = chess.engine.Limit(depth=effective_depth, time=0.60)
            required_lines = min(effective_multipv, len(root_moves) if root_moves is not None else board.legal_moves.count())
            by_depth = {}
            # A timed stop may leave rank one a depth ahead of the other candidates.
            with self.engine.analysis(board, limit, multipv=effective_multipv, root_moves=root_moves) as search:
                for info in search:
                    if (info.get('depth') is not None and info.get('score') is not None and info.get('pv')
                            and not info.get('lowerbound') and not info.get('upperbound')):
                        by_depth.setdefault(info['depth'], {})[info.get('multipv', 1)] = info
            complete = [level for level, lines in by_depth.items()
                        if all(rank in lines for rank in range(1, required_lines + 1))]
            if not complete:
                raise RuntimeError('Stockfish returned no complete candidate comparison')
            lines = by_depth[max(complete)]
            analysis = [lines[rank] for rank in range(1, required_lines + 1)]
            
            top_moves = []
            for entry in analysis:
                pv = entry.get("pv", [])
                score_obj = entry.get("score")
                
                # Relative to side to move
                pov_score = score_obj.white() if board.turn == chess.WHITE else score_obj.black()
                
                cp = pov_score.score(mate_score=10000)
                mate = pov_score.mate()
                
                # Winning-chance estimate used consistently for both candidates.
                win_pct = cp_to_win_percent(cp, mate)

                # PV notation in SAN
                pv_san = []
                temp_board = board.copy()
                for m in pv[:6]:
                    if m in temp_board.legal_moves:
                        pv_san.append(temp_board.san(m))
                        temp_board.push(m)
                    else:
                        break

                top_moves.append({
                    "move_uci": pv[0].uci() if pv else None,
                    "move_san": board.san(pv[0]) if pv and pv[0] in board.legal_moves else "",
                    "cp": cp,
                    "mate": mate,
                    "depth": entry.get('depth'),
                    "is_full_search": root_moves is None,
                    "win_percent": win_pct,
                    "pv_san": pv_san,
                    "pv_uci": [m.uci() for m in pv[:6]]
                })
            
            best = top_moves[0] if top_moves else None
            
            # White normalized evaluation (strictly for EvalBar & Graph)
            if analysis and analysis[0].get("score"):
                first_score = analysis[0]["score"]
                white_score = first_score.white()
                white_cp = white_score.score(mate_score=10000)
                white_mate = white_score.mate()
                white_win_pct = cp_to_win_percent(white_cp, white_mate)
            else:
                white_cp = 0
                white_mate = None
                white_win_pct = 50.0

            return {
                "best_move": best,
                "top_moves": top_moves,
                "eval_cp": best["cp"] if best else 0,
                "eval_mate": best["mate"] if best else None,
                "win_percent": best["win_percent"] if best else 50.0,
                "white_cp": white_cp,
                "white_mate": white_mate,
                "white_win_percent": white_win_pct
            }
        except Exception as e:
            logger.error(f"Error evaluating position: {e}")
            raise RuntimeError('Stockfish analysis failed. Restart the app and retry the review.') from e

    def _heuristic_fallback(self, board: chess.Board) -> Dict[str, Any]:
        """Material-only fixture for deterministic tests; never used for live grading."""
        from .tactics import PIECE_VALUES
        white_val = sum(PIECE_VALUES[p.piece_type] for p in board.piece_map().values() if p.color == chess.WHITE)
        black_val = sum(PIECE_VALUES[p.piece_type] for p in board.piece_map().values() if p.color == chess.BLACK)
        white_diff = white_val - black_val
        diff = white_diff if board.turn == chess.WHITE else -white_diff
        legal = list(board.legal_moves)
        best_uci = legal[0].uci() if legal else None
        best_san = board.san(legal[0]) if legal else ""
        win_pct = cp_to_win_percent(diff, None)
        white_win_pct = cp_to_win_percent(white_diff, None)
        return {
            "best_move": {
                "move_uci": best_uci,
                "move_san": best_san,
                "cp": diff,
                "mate": None,
                "win_percent": win_pct,
                "pv_san": [best_san] if best_san else [],
                "pv_uci": [best_uci] if best_uci else []
            },
            "top_moves": [],
            "eval_cp": diff,
            "eval_mate": None,
            "win_percent": win_pct,
            "white_cp": white_diff,
            "white_mate": None,
            "white_win_percent": white_win_pct
        }

    def close(self):
        with self.lock:
            if self.engine:
                try:
                    self.engine.quit()
                except Exception:
                    pass
                self.engine = None
