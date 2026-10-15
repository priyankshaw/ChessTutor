import os
import sys
import asyncio

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

import chess
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional, List
from typing import Literal

from .engine.evaluator import StockfishEvaluator, compare_played_move
from .services.analyzer import GameAnalyzer
from .services.analysis_stream import stream_analysis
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

def parse_board_move(board: chess.Board, move_uci: str, best_move_uci: Optional[str] = None) -> chess.Move:
    move = chess.Move.from_uci(move_uci)
    if not move.promotion and board.piece_at(move.from_square) == chess.Piece(chess.PAWN, board.turn) and chess.square_rank(move.to_square) in (0, 7):
        promotion = chess.QUEEN
        if best_move_uci and best_move_uci[:4] == move_uci[:4] and len(best_move_uci) == 5:
            promotion = chess.Move.from_uci(best_move_uci).promotion or chess.QUEEN
        move = chess.Move(move.from_square, move.to_square, promotion=promotion)
    return move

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
async def analyze_game_endpoint(req: AnalyzeRequest, request: Request):
    if not req.pgn or not req.pgn.strip():
        raise HTTPException(status_code=400, detail="PGN cannot be empty.")
    options = {
        "pgn_text": req.pgn, "depth": req.depth, "use_ai": req.use_ai,
        "ollama_url": req.ollama_url, "ollama_model": req.ollama_model,
        "gemini_api_key": req.gemini_api_key,
    }
    if "application/x-ndjson" in request.headers.get("accept", "").lower():
        return StreamingResponse(
            stream_analysis(analyzer, **options), media_type="application/x-ndjson",
            headers={"Cache-Control": "no-store, no-transform", "X-Accel-Buffering": "no"},
        )
    try:
        result = await analyzer.analyze_game(**options)
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/check-solution")
def check_solution_endpoint(req: CheckSolutionRequest):
    """Verifies a user's attempted move during 'Retry Move' practice mode."""
    try:
        board = chess.Board(req.fen)
        if not board.is_valid():
            raise ValueError("Invalid starting position.")
        move = parse_board_move(board, req.move_uci, req.best_move_uci)
        if move not in board.legal_moves:
            return {"is_legal": False, "is_best": False, "message": "Illegal move."}
        
        is_exact_best = move.uci() == req.best_move_uci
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
    start_fen: Optional[str] = None
    history_san: Optional[List[str]] = None
    depth: int = Field(default=14, ge=10, le=22)
    player_elo: Optional[int] = Field(default=None, gt=0, le=4000)
    prev_was_opponent_error: bool = False

@app.post("/api/evaluate-move")
def evaluate_move_endpoint(req: EvaluateMoveRequest):
    """Evaluates a single live move or exploration variation branch with Stockfish 19 NNUE."""
    try:
        from .engine.classifier import classify_move, calculate_move_accuracy, MoveClassification, CLASSIFICATION_INFO
        from .engine.explainer import generate_heuristic_explanation
        from .engine.book import check_book_move, get_game_opening

        board = chess.Board(req.fen_before)
        if not board.is_valid():
            raise ValueError("Invalid starting position.")
        if req.history_san is not None:
            try:
                replay = chess.Board(req.start_fen or chess.STARTING_FEN)
                if replay.is_valid():
                    for previous_san in req.history_san:
                        replay.push_san(previous_san)
                    if replay.fen() == board.fen():
                        board = replay
            except ValueError:
                pass
        move = parse_board_move(board, req.move_uci)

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
        played_mate = None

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
            eval_before = evaluator.evaluate_position(board_before_copy, depth=req.depth, multipv=2)
            best_move_info = eval_before.get("best_move")
            best_uci = best_move_info["move_uci"] if best_move_info else move.uci()
            best_san = best_move_info["move_san"] if best_move_info else san
            best_win_pct = best_move_info["win_percent"] if best_move_info else 50.0
            best_cp = best_move_info["cp"] if best_move_info else 0

            if board.is_checkmate():
                played_win_pct = 100.0
                played_cp = 10000
                played_mate = 0
                eval_after = None
            elif move.uci() == best_uci:
                played_win_pct = best_win_pct
                played_cp = best_cp
                played_mate = best_move_info.get('mate') if best_move_info else None
                eval_after = None
            else:
                eval_after = evaluator.evaluate_position(board, depth=req.depth, multipv=2)
                eval_before, played_info = compare_played_move(
                    evaluator, board_before_copy, move, eval_before, eval_after, req.depth)
                best_move_info = eval_before['best_move']
                best_uci = best_move_info['move_uci']
                best_san = best_move_info['move_san']
                best_win_pct = best_move_info['win_percent']
                best_cp = best_move_info['cp']
                played_cp = played_info['cp']
                played_win_pct = played_info['win_percent']
                played_mate = played_info.get('mate')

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
                is_recapture_move=is_rec,
                played_mate=played_mate,
                player_elo=req.player_elo,
                prev_was_opponent_blunder=req.prev_was_opponent_error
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
            opening_info=book_info or opening_info,
            sacrifice_info=classification_data.get('sacrifice')
        )

        # Calculate perspective-consistent evaluations (M2)
        raw_white_win = played_win_pct if color == "white" else round(100.0 - played_win_pct, 1)
        white_win_percent = round(max(3.0, min(97.0, float(raw_white_win))), 1)

        if board.is_checkmate():
            played_mate = 0
            white_mate = 0
            white_cp = 10000 if color == "white" else -10000
        else:
            white_mate = (played_mate if color == "white" else -played_mate) if played_mate is not None else None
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

frontend_dist = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend", "dist")
if os.path.exists(frontend_dist):
    from fastapi.staticfiles import StaticFiles
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")
