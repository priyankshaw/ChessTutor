import json
from pathlib import Path
import chess
import chess.engine
import chess.pgn

with Path('backend/tests/data/stockfish_1800_review.pgn').open() as source:
    game = chess.pgn.read_game(source)
board = game.board()
moves = list(game.mainline_moves())
with chess.engine.SimpleEngine.popen_uci(str(Path('backend/bin/stockfish.exe').resolve())) as engine:
    engine.configure({'Threads': 4, 'Hash': 256})
    for index in (10, 11, 14, 18, 54, 78, 80, 94):
        board = game.board()
        for move in moves[:index]:
            board.push(move)
        played = moves[index]
        print(f'\n{board.fullmove_number}{"." if board.turn else "..."}{board.san(played)} {board.fen()}', flush=True)
        lines = engine.analyse(board, chess.engine.Limit(time=2), multipv=2)
        for line in lines:
            current = board.copy()
            san = []
            for move in line['pv'][:10]:
                san.append(current.san(move))
                current.push(move)
            print('BEST', line['score'].pov(board.turn), line.get('depth'), san, flush=True)
        after = board.copy()
        after.push(played)
        line = engine.analyse(after, chess.engine.Limit(time=1))
        current = after.copy()
        san = []
        for move in line['pv'][:10]:
            san.append(current.san(move))
            current.push(move)
        print('AFTER', line['score'].pov(board.turn), san, flush=True)
