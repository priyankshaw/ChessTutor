import chess
import chess.engine
import math
import logging
from typing import Optional, Dict, Any, List
from .stockfish_manager import ensure_stockfish

logger = logging.getLogger(__name__)

def cp_to_win_percent(cp: Optional[int], mate: Optional[int]) -> float:
    """Converts centipawns or mate score into win percentage (0 to 100) using calibrated sigmoid."""
    if mate is not None:
        if mate > 0:
            return min(100.0, 100.0 - (mate - 1) * 0.2)
        elif mate < 0:
            return max(0.0, (abs(mate) - 1) * 0.2)
        # mate == 0: checkmate delivered or suffered
        return 0.0 if (cp is not None and cp < 0) else 100.0
    if cp is None:
        return 50.0
    # Standard official Lichess/Stockfish sigmoid formula
    try:
        val = 50.0 + 50.0 * (2.0 / (1.0 + math.exp(-0.00368208 * cp)) - 1.0)
        return round(max(0.0, min(100.0, val)), 1)
    except OverflowError:
        return 100.0 if cp > 0 else 0.0

def parse_wdl(wdl_obj) -> Optional[float]:
    """Extracts expected win probability directly from Stockfish NNUE WDL object."""
    if wdl_obj is None:
        return None
    try:
        wins = getattr(wdl_obj, 'wins', 0)
        draws = getattr(wdl_obj, 'draws', 0)
        losses = getattr(wdl_obj, 'losses', 0)
        total = wins + draws + losses
        if total > 0:
            return round(((wins + 0.5 * draws) / float(total)) * 100.0, 1)
    except Exception:
        pass
    return None

class StockfishEvaluator:
    def __init__(self, stockfish_path: Optional[str] = None):
        self.path = stockfish_path or ensure_stockfish()
        self.engine: Optional[chess.engine.SimpleEngine] = None
        self._init_engine()

    def _init_engine(self):
        if self.path and not self.engine:
            try:
                import sys
                import asyncio
                if sys.platform == "win32":
                    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
                self.engine = chess.engine.SimpleEngine.popen_uci(self.path)
                import os
                num_threads = max(4, min(14, (os.cpu_count() or 4) - 2))
                self.engine.configure({
                    "Threads": num_threads,
                    "Hash": 512,
                    "UCI_ShowWDL": True
                })
                logger.info(f"Stockfish 19 NNUE engine initialized with {num_threads} threads, 512MB Hash, and WDL support.")
            except Exception as e:
                import traceback
                traceback.print_exc()
                logger.error(f"Failed to start Stockfish: {repr(e)}")
                self.engine = None

    def evaluate_position(self, board: chess.Board, depth: int = 14, multipv: int = 2) -> Dict[str, Any]:
        """
        Deep position evaluation with multi-pv and native Stockfish NNUE WDL probabilities.
        Optimized with depth and safety time cap to prevent engine stalls.
        """
        if not self.engine:
            self._init_engine()
        if not self.engine:
            return self._heuristic_fallback(board)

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

        try:
            effective_depth = max(12, min(depth, 20))
            effective_multipv = min(multipv, 2)
            limit = chess.engine.Limit(depth=effective_depth, time=0.60)
            analysis = self.engine.analyse(board, limit, multipv=effective_multipv)
            
            top_moves = []
            for entry in analysis:
                pv = entry.get("pv", [])
                score_obj = entry.get("score")
                wdl_obj = entry.get("wdl")
                
                # Relative to side to move
                pov_score = score_obj.white() if board.turn == chess.WHITE else score_obj.black()
                pov_wdl = wdl_obj.white() if (wdl_obj and board.turn == chess.WHITE) else (wdl_obj.black() if wdl_obj else None)
                
                cp = pov_score.score(mate_score=10000)
                mate = pov_score.mate()
                
                # Calibrated human win percentage from centipawns / mate (Chess.com & Lichess model)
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
            return self._heuristic_fallback(board)

    def _heuristic_fallback(self, board: chess.Board) -> Dict[str, Any]:
        """Fallback evaluation if engine process is unavailable."""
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
        if self.engine:
            try:
                self.engine.quit()
            except Exception:
                pass
            self.engine = None

