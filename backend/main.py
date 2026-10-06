import os
import sys
import asyncio

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

import chess
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from typing import Literal

from .engine.evaluator import StockfishEvaluator
from .engine.stockfish_manager import ensure_stockfish
from .services.analyzer import GameAnalyzer
from .services.game_fetcher import fetch_chesscom_games, fetch_lichess_games
from .engine.opponent import StockfishOpponent, replay_game

app = FastAPI(title="ChessTutor API", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

evaluator = StockfishEvaluator()
analyzer = GameAnalyzer(evaluator)
opponent = StockfishOpponent()

@app.on_event("shutdown")
def shutdown_event():
    evaluator.close()
    opponent.close()


class OpponentMoveRequest(BaseModel):
    start_fen: str = Field(default=chess.STARTING_FEN, max_length=120)
    moves: List[str] = Field(default_factory=list, max_length=2000)
    level: Literal["1800", "2000", "2200", "2500", "max"] = "1800"
    think_time: float = Field(default=3.0, ge=0.1, le=30.0)
    game_id: str = Field(min_length=1, max_length=100)


@app.post("/api/play/move")
def opponent_move_endpoint(req: OpponentMoveRequest):
    try:
        board = replay_game(req.start_fen, req.moves)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    try:
        return opponent.choose_move(board, req.level, req.think_time, req.game_id)
    except (RuntimeError, OSError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

class AnalyzeRequest(BaseModel):
    pgn: str
    depth: int = Field(default=16, ge=10, le=22)
    use_ai: bool = False
    ollama_url: Optional[str] = "http://localhost:11434"
    ollama_model: Optional[str] = "llama3.2"
    gemini_api_key: Optional[str] = None

class CheckSolutionRequest(BaseModel):
    fen: str
    move_uci: str
    best_move_uci: str

@app.get("/api/status")
def get_status():
    sf_ready = evaluator.engine is not None
    return {
        "status": "online",
        "engine": "Stockfish 19 NNUE (12 Threads, 512MB Hash, WDL)",
        "stockfish_ready": sf_ready,
        "stockfish_path": evaluator.path
    }

@app.post("/api/analyze")
async def analyze_game_endpoint(req: AnalyzeRequest):
    if not req.pgn or not req.pgn.strip():
        raise HTTPException(status_code=400, detail="PGN cannot be empty.")
    try:
        result = await analyzer.analyze_game(
            pgn_text=req.pgn,
            depth=req.depth,
            use_ai=req.use_ai,
            ollama_url=req.ollama_url,
            ollama_model=req.ollama_model,
            gemini_api_key=req.gemini_api_key
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/check-solution")
def check_solution_endpoint(req: CheckSolutionRequest):
    """Verifies a user's attempted move during 'Retry Move' practice mode."""
    try:
        board = chess.Board(req.fen)
        move = chess.Move.from_uci(req.move_uci)
        if move not in board.legal_moves:
            return {"is_legal": False, "is_best": False, "message": "Illegal move."}
        
        is_exact_best = req.move_uci == req.best_move_uci
        san = board.san(move)

        if is_exact_best:
            return {
                "is_legal": True,
                "is_best": True,
                "san": san,
                "message": f"Brilliant! {san} was the best move."
            }

        # Check if alternative move is also strong
        return {
            "is_legal": True,
            "is_best": False,
            "san": san,
            "message": f"{san} is not the best move. Try again or view solution."
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

class EvaluateMoveRequest(BaseModel):
    fen_before: str
    move_uci: str
    history_san: Optional[List[str]] = []
    depth: int = 14

@app.post("/api/evaluate-move")
def evaluate_move_endpoint(req: EvaluateMoveRequest):
    """Evaluates a single live move or exploration variation branch with Stockfish 19 NNUE."""
    try:
        from .engine.classifier import classify_move, calculate_move_accuracy, MoveClassification, CLASSIFICATION_INFO
        from .engine.explainer import generate_heuristic_explanation
        from .engine.book import check_book_move, get_game_opening

        board = chess.Board(req.fen_before)
        move = chess.Move.from_uci(req.move_uci)

        # Handle auto-queen promotion if not specified
        if not move.promotion and board.piece_at(move.from_square) and board.piece_at(move.from_square).piece_type == chess.PAWN:
            to_rank = chess.square_rank(move.to_square)
            if (board.turn == chess.WHITE and to_rank == 7) or (board.turn == chess.BLACK and to_rank == 0):
                move = chess.Move(move.from_square, move.to_square, promotion=chess.QUEEN)

        if move not in board.legal_moves:
            return {"is_legal": False, "message": "Illegal move."}

        san = board.san(move)
        color = "white" if board.turn == chess.WHITE else "black"
        from_sq = chess.square_name(move.from_square)
        to_sq = chess.square_name(move.to_square)

        board_before_copy = board.copy()
        board.push(move)
        fen_after = board.fen()

        # Check opening book (supports full ECO A00-E99 sequence prefix, exact match, and FEN transpositions)
        new_history = list(req.history_san or []) + [san]
        book_info = check_book_move(new_history, board_after=board)
        is_book = book_info is not None
        opening_info = get_game_opening(new_history, board_after=board)

        from .engine.tactics import is_recapture
        is_rec = is_recapture(board_before_copy, move)

        if is_book:
            played_win_pct = 50.0
            played_cp = 15 if color == "white" else -15
            best_uci = move.uci()
            best_san = san
            best_cp = played_cp
            best_win_pct = 50.0
            eval_after = None
            eval_before = {
                "best_move": {"move_uci": best_uci, "move_san": best_san, "cp": best_cp, "win_percent": 50.0},
                "eval_cp": best_cp,
                "eval_mate": None,
                "win_percent": 50.0
            }
            best_move_info = eval_before["best_move"]
            c_key = MoveClassification.BOOK
            classification_data = {
                "classification": MoveClassification.BOOK,
                **CLASSIFICATION_INFO[MoveClassification.BOOK],
                "win_loss": 0.0,
                "cp_loss": 0
            }
            move_accuracy = 100.0
        else:
            # 1. Evaluate board before move with Stockfish
            eval_before = evaluator.evaluate_position(board_before_copy, depth=min(req.depth, 16), multipv=2)
            best_move_info = eval_before.get("best_move")
            best_uci = best_move_info["move_uci"] if best_move_info else move.uci()
            best_san = best_move_info["move_san"] if best_move_info else san
            best_win_pct = best_move_info["win_percent"] if best_move_info else 50.0
            best_cp = best_move_info["cp"] if best_move_info else 0

            if board.is_checkmate():
                played_win_pct = 100.0
                played_cp = 10000
                eval_after = None
            elif move.uci() == best_uci:
                played_win_pct = best_win_pct
                played_cp = best_cp
                eval_after = None
            else:
                eval_after = evaluator.evaluate_position(board, depth=min(req.depth, 16), multipv=1)
                opp_win_pct = eval_after.get("win_percent", 50.0)
                played_win_pct = round(100.0 - opp_win_pct, 1)
                opp_cp = eval_after.get("eval_cp", 0)
                played_cp = -opp_cp if opp_cp is not None else 0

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
                is_recapture_move=is_rec
            )
            c_key = classification_data["classification"]
            win_loss = classification_data.get("win_loss", 0.0)
            cp_loss = classification_data.get("cp_loss", 0)
            if is_book or c_key == MoveClassification.FORCED:
                move_accuracy = 100.0
            else:
                move_accuracy = calculate_move_accuracy(win_loss, cp_loss, classification=c_key)

        # 3. Dynamic GM Explanation
        explanation = generate_heuristic_explanation(
            board_before=board_before_copy,
            board_after=board,
            played_move=move,
            best_move_obj=best_move_info,
            eval_after_obj=eval_after,
            classification=c_key,
            opening_info=book_info or opening_info
        )

        # Calculate perspective-consistent evaluations (M2)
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

        return {
            "is_legal": True,
            "san": san,
            "uci": move.uci(),
            "from_square": from_sq,
            "to_square": to_sq,
            "color": color,
            "fen_before": req.fen_before,
            "fen_after": fen_after,
            "opening": opening_info,
            "book_info": book_info,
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
                "uci": best_uci,
                "san": best_san,
                "cp": best_cp
            },
            "classification": classification_data,
            "move_accuracy": round(move_accuracy, 1),
            "explanation": explanation,
            "is_check": board.is_check(),
            "is_checkmate": board.is_checkmate(),
            "is_stalemate": board.is_stalemate(),
            "is_game_over": board.is_game_over()
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

class ExplorePositionRequest(BaseModel):
    fen: Optional[str] = None
    history_san: Optional[List[str]] = []

@app.post("/api/openings/explore")
def explore_opening_endpoint(req: ExplorePositionRequest):
    try:
        from .services.opening_explorer import opening_explorer
        return opening_explorer.explore(fen=req.fen, history_san=req.history_san)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/openings/popular")
def get_popular_openings_endpoint(limit: int = 40, side: str = "both"):
    try:
        from .services.opening_explorer import opening_explorer
        return opening_explorer.get_popular(limit=limit, side=side)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/openings/search")
def search_openings_endpoint(q: str = "", category: str = "all", limit: int = 50, side: str = "both"):
    try:
        from .services.opening_explorer import opening_explorer
        return opening_explorer.search(query=q, category=category, limit=limit, side=side)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/games/chesscom/{username}")
async def get_chesscom_games(username: str, limit: int = 10):
    try:
        games = await fetch_chesscom_games(username, limit=limit)
        return {"games": games}
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))

@app.get("/api/games/lichess/{username}")
async def get_lichess_games(username: str, limit: int = 10):
    try:
        games = await fetch_lichess_games(username, limit=limit)
        return {"games": games}
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))

@app.get("/api/sample-games")
def get_sample_games():
    return [
        {
            "id": "opera-game",
            "name": "The Opera Game (Morphy vs Duke of Brunswick, 1858)",
            "description": "Paul Morphy's timeless attacking masterpiece featuring queen and rook sacrifices.",
            "pgn": """[Event "Paris Opera"]
[Site "Paris FRA"]
[Date "1858.11.02"]
[White "Paul Morphy"]
[Black "Duke Karl / Count Isouard"]
[Result "1-0"]
[ECO "C41"]

1. e4 e5 2. Nf3 d6 3. d4 Bg4 4. dxe5 Bxf3 5. Qxf3 dxe5 6. Bc4 Nf6 7. Qb3 Qe7 8. Nc3 c6 9. Bg5 b5 10. Nxb5 cxb5 11. Bxb5+ Nbd7 12. O-O-O Rd8 13. Rxd7 Rxd7 14. Rd1 Qe6 15. Bxd7+ Nxd7 16. Qb8+ Nxb8 17. Rd8# 1-0"""
        },
        {
            "id": "game-of-the-century",
            "name": "Game of the Century (Donald Byrne vs Bobby Fischer, 1956)",
            "description": "13-year-old Bobby Fischer plays the astonishing 17...Be6!! queen sacrifice.",
            "pgn": """[Event "Third Rosenwald Trophy"]
[Site "New York, NY USA"]
[Date "1956.10.17"]
[White "Donald Byrne"]
[Black "Robert James Fischer"]
[Result "0-1"]
[ECO "D92"]

1. Nf3 Nf6 2. c4 g6 3. Nc3 Bg7 4. d4 O-O 5. Bf4 d5 6. Qb3 dxc4 7. Qxc4 c6 8. e4 Nbd7 9. Rd1 Nb6 10. Qc5 Bg4 11. Bg5 Na4 12. Qa3 Nxc3 13. bxc3 Nxe4 14. Bxe7 Qb6 15. Bc4 Nxc3 16. Bc5 Rfe8+ 17. Kf1 Be6 18. Bxb6 Bxc4+ 19. Kg1 Ne2+ 20. Kf1 Nxd4+ 21. Kg1 Ne2+ 22. Kf1 Nc3+ 23. Kg1 axb6 24. Qb4 Ra4 25. Qxb6 Nxd1 26. h3 Rxa2 27. Kh2 Nxf2 28. Re1 Rxe1 29. Qd8+ Bf8 30. Nxe1 Bd5 31. Nf3 Ne4 32. Qb8 b5 33. h4 h5 34. Ne5 Kg7 35. Kg1 Bc5+ 36. Kf1 Ng3+ 37. Ke1 Bb4+ 38. Kd1 Bb3+ 39. Kc1 Ne2+ 40. Kb1 Nc3+ 41. Kc1 Rc2# 0-1"""
        },
        {
            "id": "kasparov-immortal",
            "name": "Kasparov's Immortal (Garry Kasparov vs Veselin Topalov, 1999)",
            "description": "Garry Kasparov uncorks 24.Rxd4!! initiating an iconic king hunt across the board.",
            "pgn": """[Event "Hoogovens Group A"]
[Site "Wijk aan Zee NED"]
[Date "1999.01.20"]
[White "Garry Kasparov"]
[Black "Veselin Topalov"]
[Result "1-0"]
[ECO "B07"]

1. e4 d6 2. d4 Nf6 3. Nc3 g6 4. Be3 Bg7 5. Qd2 c6 6. f3 b5 7. Nge2 Nbd7 8. Bh6 Bxh6 9. Qxh6 Bb7 10. a3 e5 11. O-O-O Qe7 12. Kb1 a6 13. Nc1 O-O-O 14. Nb3 exd4 15. Rxd4 c5 16. Rd1 Nb6 17. g3 Kb8 18. Na5 Ba8 19. Bh3 d5 20. Qf4+ Ka7 21. Rhe1 d4 22. Nd5 Nbxd5 23. exd5 Qd6 24. Rxd4 cxd4 25. Re7+ Kb6 26. Qxd4+ Kxa5 27. b4+ Ka4 28. Qc3 Qxd5 29. Ra7 Bb7 30. Rxb7 Qc4 31. Qxf6 Kxa3 32. Qxa6+ Kxb4 33. c3+ Kxc3 34. Qa1+ Kd2 35. Qb2+ Kd1 36. Bf1 Rd2 37. Rd7 Rxd7 38. Bxc4 bxc4 39. Qxh8 Rd3 40. Qa8 c3 41. Qa4+ Ke1 42. f4 f5 43. Kc1 Rd2 44. Qa7 1-0"""
        },
        {
            "id": "amateur-game",
            "name": "Club Player Game (Tactical Mistakes & Blunders)",
            "description": "A sharp game between 1200-rated players showcasing typical tactical blunders, missed forks, and refutations.",
            "pgn": """[Event "Live Chess"]
[Site "ChessTutor"]
[Date "2026.01.15"]
[White "AttackingPlayer (1250)"]
[Black "TacticalKnight (1210)"]
[Result "1-0"]
[ECO "C50"]

1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. d3 Nf6 5. Bg5 h6 6. Bh4 d6 7. Nc3 g5 8. Bg3 Bg4 9. h3 Bh5 10. Nd5 Nd4 11. c3 Nxf3+ 12. gxf3 c6 13. Ne3 Qb6 14. Qe2 O-O-O 15. O-O-O d5 16. exd5 cxd5 17. Bb3 Rhe8 18. Ng4 e4 19. dxe4 dxe4 20. Rxd8+ Rxd8 21. Nxf6 Bxf3 22. Qc4 Bxh1 23. Nxe4 Bxe4 24. Qxe4 Bxf2 25. Qf5+ Rd7 26. Bxf2 Qd6 27. Bd4 Qf4+ 28. Qxf4 gxf4 29. Kd2 Re7 30. Bd5 b6 31. Bf3 Kc7 32. Kd3 Kd6 33. Bf2 Ke5 34. Bd4+ Kf5 35. Bf2 Rd7+ 36. Kc2 Rd6 37. a4 Kg5 38. a5 bxa5 39. Bxa7 Kh4 40. Bb8 Rf6 41. Be5 Rf5 42. Bc7 Kxh3 43. Be4 Rf6 44. Be5 Re6 45. Bf5+ Kg3 46. Bxe6 fxe6 47. Kd2 h5 48. Ke2 h4 49. Kf1 h3 50. Kg1 Kf3 51. c4 Ke4 52. Bc7 e5 53. c5 Kd5 54. Bd6 f3 55. Kh2 e4 56. Kxh3 e3 57. Kg3 f2 58. Kg2 a4 59. Kf1 Kc6 60. Ke2 Kd5 61. Bf8 Kc6 62. Be7 Kd5 63. Bf8 Kc6 64. Bh6 Kxc5 65. Bxe3+ Kc4 66. Bxf2 Kb3 67. Bd4 a3 68. bxa3 Kxa3 1/2-1/2"""
        }
    ]

frontend_dist = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend", "dist")
if os.path.exists(frontend_dist):
    from fastapi.staticfiles import StaticFiles
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")
