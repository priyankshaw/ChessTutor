"""Independent native-engine checks for the supplied screenshots."""
import json
from pathlib import Path
from tools.paths import ARTIFACT_DIR

import chess
import chess.engine
import chess.pgn

with Path('backend/tests/data/stockfish_1800_long_review.pgn').open() as source:
    game = chess.pgn.read_game(source)
moves = list(game.mainline_moves())
assert len(moves) == 160 and not game.errors
results = []
with chess.engine.SimpleEngine.popen_uci('backend/bin/stockfish.exe') as engine:
    engine.configure({'Threads': 2, 'Hash': 128})
    for ply, candidates in ((17, ['O-O', 'Bxc3+', 'Bg4']), (32, ['Qb2', 'Qd3', 'Qb3'])):
        board = game.board()
        for move in moves[:ply]:
            board.push(move)
        for san in candidates:
            engine.configure({'Clear Hash': None})
            info = engine.analyse(board, chess.engine.Limit(time=5), root_moves=[board.parse_san(san)])
            replay = board.copy()
            line = []
            for move in info['pv'][:10]:
                line.append(replay.san(move))
                replay.push(move)
            record = {'ply_before': ply, 'fen': board.fen(), 'move': san,
                      'cp_for_mover': info['score'].pov(board.turn).score(mate_score=10000),
                      'depth': info.get('depth'), 'line': line}
            results.append(record)
            print(json.dumps(record), flush=True)
        if ply == 32:
            branch = board.copy()
            branch.push_san('Qb2')
            branch.push_san('Nxc4')
            assert branch.piece_at(chess.C4) == chess.Piece(chess.KNIGHT, chess.BLACK)
            assert chess.B2 in branch.attacks(chess.C4)
            assert 'Qxb7' in [branch.san(move) for move in branch.legal_moves]
            engine.configure({'Clear Hash': None})
            info = engine.analyse(branch, chess.engine.Limit(time=5), multipv=3)
            for entry in info:
                replay = branch.copy()
                line = []
                for move in entry['pv'][:8]:
                    line.append(replay.san(move))
                    replay.push(move)
                record = {'case': 'after Qb2 Nxc4', 'cp_for_white': entry['score'].white().score(mate_score=10000), 'depth': entry.get('depth'), 'line': line}
                results.append(record)
                print(json.dumps(record), flush=True)
(ARTIFACT_DIR / 'new_cases_verified.json').write_text(json.dumps(results), encoding='utf-8')
