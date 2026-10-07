from pathlib import Path
from tools.paths import ARTIFACT_DIR
import json
import chess
import chess.engine
import chess.pgn

with Path('backend/tests/data/stockfish_1800_review.pgn').open() as source:
    game = chess.pgn.read_game(source)
board = game.board()
for move in list(game.mainline_moves())[:19]:
    board.push(move)

def describe(info, position, color):
    line = []
    replay = position.copy()
    for move in info.get('pv', [])[:12]:
        line.append(replay.san(move))
        replay.push(move)
    return {'cp': info['score'].pov(color).score(mate_score=10000),
            'mate': info['score'].pov(color).mate(), 'depth': info.get('depth'), 'line': line}

with chess.engine.SimpleEngine.popen_uci(str(Path('backend/bin/stockfish.exe').resolve())) as engine:
    engine.configure({'Threads': 4, 'Hash': 256})
    results = {}
    for san in ['Nxd3+', 'Ng4']:
        info = engine.analyse(board, chess.engine.Limit(time=5), root_moves=[board.parse_san(san)])
        results[san] = describe(info, board, board.turn)
        print(san, results[san], flush=True)
    current = board.copy()
    for san in ['Nxd3+', 'Qxd3', 'Ne8']:
        current.push_san(san)
    info = engine.analyse(current, chess.engine.Limit(time=5))
    results['game_continuation'] = describe(info, current, board.turn)
    print('AFTER Nxd3+ Qxd3 Ne8', results['game_continuation'], flush=True)
(ARTIFACT_DIR / 'exchange_audit.json').write_text(json.dumps(results, indent=2))
