import io
import asyncio
import chess
import chess.pgn
import logging
from typing import Dict, Any, List, Optional
from ..engine.evaluator import StockfishEvaluator
from ..engine.classifier import (
    classify_move,
    calculate_game_accuracy,
    calculate_move_accuracy,
    estimate_performance_rating,
    MoveClassification
)
from ..engine.explainer import generate_heuristic_explanation, generate_enhanced_ai_explanation
from ..engine.book import check_book_move, get_game_opening

logger = logging.getLogger(__name__)

class GameAnalyzer:
    def __init__(self, evaluator: StockfishEvaluator):
        self.evaluator = evaluator

    async def analyze_game(
        self,
        pgn_text: str,
        depth: int = 18,
        use_ai: bool = False,
        ollama_url: Optional[str] = None,
        ollama_model: Optional[str] = None,
        gemini_api_key: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Parses PGN and performs deep move-by-move Stockfish evaluation with WDL accuracy and dynamic GM explanations.
        """
        pgn_io = io.StringIO(pgn_text.strip())
        game = chess.pgn.read_game(pgn_io)
        if not game:
            raise ValueError("Invalid PGN text. Could not parse chess game.")

        headers = {k: v for k, v in game.headers.items()}
        board = game.board()

        moves = list(game.mainline_moves())
        total_moves = len(moves)
        
        history_san: List[str] = []
        still_in_book = True
        analyzed_positions: List[Dict[str, Any]] = []

        white_accuracies: List[float] = []
        black_accuracies: List[float] = []

        all_tiers = [
            MoveClassification.BRILLIANT, MoveClassification.GREAT, MoveClassification.BEST,
            MoveClassification.EXCELLENT, MoveClassification.GOOD, MoveClassification.BOOK,
            MoveClassification.INACCURACY, MoveClassification.MISTAKE, MoveClassification.MISS,
            MoveClassification.BLUNDER, MoveClassification.FORCED
        ]
        classification_counts = {
            "white": {k: 0 for k in all_tiers},
            "black": {k: 0 for k in all_tiers}
        }

        prev_classification = None
        position_cache: Dict[str, Dict[str, Any]] = {}

        def get_eval(board_obj: chess.Board) -> Dict[str, Any]:
            fen_key = board_obj.fen()
            if fen_key not in position_cache:
                position_cache[fen_key] = self.evaluator.evaluate_position(board_obj, depth=min(depth, 16), multipv=2)
            return position_cache[fen_key]

        from ..engine.tactics import is_recapture

        for idx, move in enumerate(moves):
            color = "white" if board.turn == chess.WHITE else "black"
            move_number = (idx // 2) + 1
            san = board.san(move)
            history_san.append(san)
            fen_before = board.fen()
            from_sq = chess.square_name(move.from_square)
            to_sq = chess.square_name(move.to_square)
            
            board_before_copy = board.copy()
            is_rec = is_recapture(board_before_copy, move)
            board.push(move)
            fen_after = board.fen()

            # 1. Opening book check (unbroken sequence rule: once off-book, always off-book)
            if still_in_book:
                book_info = check_book_move(history_san, board_after=board)
                if book_info is not None:
                    is_book = True
                else:
                    is_book = False
                    still_in_book = False
            else:
                book_info = None
                is_book = False

            if is_book:
                # FAST PATH: Standard opening theory does not require heavy engine search
                best_uci = move.uci()
                best_san = san
                best_win_pct = 50.0
                best_cp = 15 if color == "white" else -15
                played_win_pct = 50.0
                played_cp = best_cp
                eval_before = {
                    "best_move": {
                        "move_uci": best_uci,
                        "move_san": best_san,
                        "cp": best_cp,
                        "mate": None,
                        "win_percent": 50.0,
                        "pv_san": [best_san],
                        "pv_uci": [best_uci]
                    },
                    "top_moves": [],
                    "eval_cp": best_cp,
                    "eval_mate": None,
                    "win_percent": 50.0
                }
                eval_after = None
                best_move_info = eval_before["best_move"]
            else:
                # 2. Evaluate position BEFORE move with Stockfish (cached)
                eval_before = await asyncio.to_thread(get_eval, board_before_copy)
                best_move_info = eval_before.get("best_move")
                best_uci = best_move_info["move_uci"] if best_move_info else move.uci()
                best_san = best_move_info["move_san"] if best_move_info else san
                best_win_pct = best_move_info["win_percent"] if best_move_info else 50.0
                best_cp = best_move_info["cp"] if best_move_info else 0

                # 3. Check if current move delivered checkmate
                if board.is_checkmate():
                    played_win_pct = 100.0
                    played_cp = 10000
                    eval_after = None
                # If played move is identical to best move, synchronize evaluations without extra search
                elif move.uci() == best_uci:
                    played_win_pct = best_win_pct
                    played_cp = best_cp
                    eval_after = None
                else:
                    # 4. Evaluate position AFTER move (opponent's perspective, cached)
                    eval_after = await asyncio.to_thread(get_eval, board)
                    opp_win_pct = eval_after.get("win_percent", 50.0)
                    played_win_pct = round(100.0 - opp_win_pct, 1)
                    
                    opp_cp = eval_after.get("eval_cp", 0)
                    played_cp = -opp_cp if opp_cp is not None else 0

            # 5. Classify Move
            prev_was_blunder = (prev_classification in [MoveClassification.BLUNDER, MoveClassification.MISTAKE])
            classification_data = classify_move(
                board_before=board_before_copy,
                board_after=board,
                played_move=move,
                best_move_uci=best_uci,
                top_moves=eval_before.get("top_moves", []),
                played_win_pct=played_win_pct,
                best_win_pct=best_win_pct,
                played_cp=played_cp,
                best_cp=best_cp,
                is_book_move=is_book,
                prev_was_opponent_blunder=prev_was_blunder,
                is_recapture_move=is_rec
            )

            c_key = classification_data["classification"]
            prev_classification = c_key
            classification_counts[color][c_key] += 1

            # Win loss, cp loss and move accuracy score
            win_loss = classification_data.get("win_loss", 0.0)
            cp_loss = classification_data.get("cp_loss", 0)

            if is_book:
                move_accuracy = 100.0
            else:
                move_accuracy = calculate_move_accuracy(win_loss, cp_loss, classification=c_key)

            if c_key != MoveClassification.FORCED:
                if color == "white":
                    white_accuracies.append(move_accuracy)
                else:
                    black_accuracies.append(move_accuracy)

            # 6. Generate Dynamic GM Explanation
            explanation = generate_heuristic_explanation(
                board_before=board_before_copy,
                board_after=board,
                played_move=move,
                best_move_obj=best_move_info,
                eval_after_obj=eval_after,
                classification=c_key,
                opening_info=book_info,
                sacrifice_info=classification_data.get("sacrifice")
            )

            # 7. Optional AI enhancement with strict timeout protection
            if use_ai and c_key in [
                MoveClassification.BRILLIANT, MoveClassification.BLUNDER,
                MoveClassification.MISS, MoveClassification.MISTAKE
            ]:
                try:
                    explanation = await asyncio.wait_for(
                        generate_enhanced_ai_explanation(
                            heuristic=explanation,
                            board_fen=fen_before,
                            played_san=san,
                            best_san=best_san,
                            classification=classification_data["name"],
                            ollama_url=ollama_url,
                            ollama_model=ollama_model,
                            gemini_api_key=gemini_api_key
                        ),
                        timeout=1.5
                    )
                except Exception:
                    pass

            # Perspective-consistent evaluation computation (M2)
            raw_white_win = played_win_pct if color == "white" else round(100.0 - played_win_pct, 1)
            white_win_percent = round(max(3.0, min(97.0, float(raw_white_win))), 1)

            if board.is_checkmate():
                played_mate = 0
                white_mate = 0
                white_cp = 10000 if color == "white" else -10000
            elif eval_after is not None and eval_after.get("eval_mate") is not None:
                opp_mate = eval_after.get("eval_mate")
                played_mate = -opp_mate
                white_mate = played_mate if color == "white" else -played_mate
                white_cp = played_cp if color == "white" else -played_cp
            else:
                raw_mate = eval_before.get("eval_mate")
                played_mate = raw_mate
                white_mate = (raw_mate if color == "white" else -raw_mate) if raw_mate is not None else None
                white_cp = played_cp if color == "white" else -played_cp

            analyzed_positions.append({
                "ply": idx + 1,
                "move_number": move_number,
                "color": color,
                "san": san,
                "uci": move.uci(),
                "from_square": from_sq,
                "to_square": to_sq,
                "fen_before": fen_before,
                "fen_after": fen_after,
                "move_accuracy": round(move_accuracy, 1),
                "eval": {
                    "cp": played_cp,
                    "mate": played_mate,
                    "white_mate": white_mate,
                    "white_cp": white_cp,
                    "win_percent": played_win_pct,
                    "best_win_percent": best_win_pct,
                    "white_win_percent": white_win_percent
                },
                "best_move": {
                    "san": best_san,
                    "uci": best_uci,
                    "pv_san": best_move_info.get("pv_san", []) if best_move_info else []
                },
                "classification": classification_data,
                "explanation": explanation
            })

        # Calculate final Game CAPS2 Accuracy & Performance Ratings
        white_accuracy = calculate_game_accuracy(white_accuracies)
        black_accuracy = calculate_game_accuracy(black_accuracies)
        result_str = headers.get("Result", "")
        
        def parse_elo(val):
            try:
                return int(val) if val and str(val).isdigit() else None
            except Exception:
                return None

        white_elo = parse_elo(headers.get("WhiteElo"))
        black_elo = parse_elo(headers.get("BlackElo"))

        white_perf = estimate_performance_rating(
            white_accuracy,
            is_winner=(result_str == "1-0"),
            player_elo=white_elo,
            opp_elo=black_elo
        )
        black_perf = estimate_performance_rating(
            black_accuracy,
            is_winner=(result_str == "0-1"),
            player_elo=black_elo,
            opp_elo=white_elo
        )
        detected_opening = get_game_opening(history_san, board_after=board)

        return {
            "headers": headers,
            "opening": detected_opening,
            "accuracy": {
                "white": white_accuracy,
                "black": black_accuracy,
                "white_performance": white_perf,
                "black_performance": black_perf
            },
            "counts": classification_counts,
            "positions": analyzed_positions,
            "total_plies": total_moves
        }
