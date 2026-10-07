"""Check the disputed recapture from the position before Black's seventh move."""
import json
from pathlib import Path
from tools.paths import ARTIFACT_DIR

import chess
import chess.engine
import chess.pgn

with Path('backend/tests/data/ragozin_beginner_review.pgn').open() as source:
    game = chess.pgn.read_game(source)
board = game.board()
for move in list(game.mainline_moves())[:13]:
    board.push(move)
engine = chess.engine.SimpleEngine.popen_uci('backend/bin/stockfish.exe')
engine.configure({'Threads': 2, 'Hash': 128})
results = []
try:
    for san in ['Nxd5', 'exd5']:
        engine.configure({'Clear Hash': None})
        root = board.parse_san(san)
        info = engine.analyse(board, chess.engine.Limit(time=5), root_moves=[root])
        replay = board.copy()
        line = []
        for move in info['pv'][:8]:
            line.append(replay.san(move))
            replay.push(move)
        result = {'move': san, 'black_cp': info['score'].pov(chess.BLACK).score(mate_score=10000), 'depth': info['depth'], 'line': line}
        results.append(result)
        print(result)
    played = board.copy()
    played.push_san('Nxd5')
    played.push_san('e4')
    assert chess.D5 in played.attacks(chess.E4)
    best = board.copy()
    best.push_san('exd5')
    assert {chess.E4, chess.C4} <= set(best.attacks(chess.D5))
    assert best.piece_at(chess.F6) == chess.Piece(chess.KNIGHT, chess.BLACK)
    assert chess.H7 in best.attacks(chess.F6)
    best.push_san('e4')
    best.push_san('dxe4')
    (ARTIFACT_DIR / 'recapture_choice_verified.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
finally:
    engine.quit()
