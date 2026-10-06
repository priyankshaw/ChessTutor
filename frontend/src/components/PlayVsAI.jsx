import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Chess } from 'chess.js';
import { API_BASE } from '../config';
import { soundFx } from '../utils/sound';
import ChessBoard from './ChessBoard';
import useResponsiveBoard from '../hooks/useResponsiveBoard';

const LEVELS = ['1800', '2000', '2200', '2500', 'max'];
const buttonClass = 'rounded-xl border border-[#454139] bg-[#282620] px-4 py-2 text-sm font-bold hover:border-[#81b64c] disabled:opacity-40 disabled:cursor-not-allowed';
const selectClass = 'w-full rounded-xl border border-[#454139] bg-[#181714] p-3 text-sm text-white';
const opponentName = level => level === 'max' ? 'Stockfish Maximum' : `Stockfish ${level}`;

function replay(moves) {
  const game = new Chess();
  moves.forEach(uci => game.move({ from: uci.slice(0, 2), to: uci.slice(2, 4), promotion: uci[4] }));
  return game;
}

function outcome(game, resigned, playerColor) {
  if (resigned) return { result: playerColor === 'w' ? '0-1' : '1-0', message: 'You resigned.' };
  if (game.isCheckmate()) return { result: game.turn() === 'w' ? '0-1' : '1-0', message: game.turn() === playerColor ? 'Checkmate. Stockfish wins.' : 'Checkmate. You win!' };
  if (game.isStalemate()) return { result: '1/2-1/2', message: 'Draw by stalemate.' };
  if (game.isThreefoldRepetition()) return { result: '1/2-1/2', message: 'Draw by threefold repetition.' };
  if (game.isInsufficientMaterial()) return { result: '1/2-1/2', message: 'Draw by insufficient material.' };
  if (game.isDrawByFiftyMoves()) return { result: '1/2-1/2', message: 'Draw by the fifty-move rule.' };
  return null;
}

export default function PlayVsAI({ settings, boardSize, onResize, onReview, flipped, onSetFlipped, onClose }) {
  const { containerRef, size: fittedBoardSize } = useResponsiveBoard(boardSize);
  const [level, setLevel] = useState('1800');
  const [side, setSide] = useState('white');
  const [thinkTime, setThinkTime] = useState(3);
  const [session, setSession] = useState(null);
  const [moves, setMoves] = useState([]);
  const [resigned, setResigned] = useState(false);
  const [thinking, setThinking] = useState(false);
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);
  const [promotion, setPromotion] = useState(null);
  const [lastSearch, setLastSearch] = useState(null);
  const board = useMemo(() => replay(moves), [moves]);
  const boardRef = useRef(board);
  boardRef.current = board;
  const end = session ? outcome(board, resigned, session.color) : null;
  const humanTurn = !!session && !end && board.turn() === session.color;
  const history = board.history({ verbose: true });

  const playSound = move => {
    if (!settings.soundEnabled) return;
    if (/[+#]/.test(move.san)) soundFx.playCheck();
    else if (move.san.includes('x')) soundFx.playCapture();
    else soundFx.playMove();
  };
  const soundEnabled = settings.soundEnabled;

  useEffect(() => {
    if (!session || end || humanTurn) return;
    const controller = new AbortController();
    let active = true;
    const expectedFen = board.fen();
    setThinking(true);
    setError('');
    fetch(`${API_BASE}/api/play/move`, {
      method: 'POST', signal: controller.signal,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ moves, level: session.level, think_time: session.thinkTime, game_id: session.id }),
    }).then(async response => {
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'Stockfish could not move.');
      if (!active) return;
      if (!data.move_uci) throw new Error('Stockfish returned no move. Please retry.');
      if (data.fen_before !== expectedFen) throw new Error('Position mismatch. Please retry.');
      const next = replay([...moves, data.move_uci]);
      if (next.fen() !== data.fen_after) throw new Error('Invalid Stockfish response. Please retry.');
      boardRef.current = next;
      setThinking(false);
      setMoves([...moves, data.move_uci]);
      setLastSearch(data);
      if (soundEnabled) {
        if (/[+#]/.test(data.san)) soundFx.playCheck();
        else if (data.san.includes('x')) soundFx.playCapture();
        else soundFx.playMove();
      }
    }).catch(err => {
      if (active && err.name !== 'AbortError') setError(err.message);
    }).finally(() => {
      if (active) setThinking(false);
    });
    return () => { active = false; controller.abort(); };
    // Sound changes should not restart a running search. Position changes do.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [session, moves, resigned, retry]);

  const startGame = () => {
    const color = side === 'random' ? (Math.random() < 0.5 ? 'w' : 'b') : side === 'white' ? 'w' : 'b';
    boardRef.current = new Chess();
    setSession({ id: crypto.randomUUID(), color, level, thinkTime });
    setMoves([]);
    setResigned(false);
    setPromotion(null);
    setError('');
    setThinking(false);
    setLastSearch(null);
    onSetFlipped(color === 'b');
  };

  const commitMove = (from, to, promote) => {
    const game = boardRef.current;
    if (!session || outcome(game, resigned, session.color) || game.turn() !== session.color) return;
    try {
      const move = game.move({ from, to, promotion: promote });
      setPromotion(null);
      setError('');
      setLastSearch(null);
      setMoves(game.history({ verbose: true }).map(m => `${m.from}${m.to}${m.promotion || ''}`));
      playSound(move);
    } catch { /* Ignore illegal board gestures. */ }
  };

  const makeMove = (from, to) => {
    if (!humanTurn || promotion) return;
    const legal = boardRef.current.moves({ square: from, verbose: true }).filter(move => move.to === to);
    if (!legal.length) return;
    if (legal.some(move => move.promotion)) setPromotion({ from, to });
    else commitMove(from, to);
  };

  const undo = () => {
    // Remove the last human move and any subsequent reply, including pending replies.
    let index = history.length - 1;
    while (index >= 0 && history[index].color !== session.color) index--;
    if (index < 0) return;
    const nextMoves = moves.slice(0, index);
    boardRef.current = replay(nextMoves);
    setMoves(nextMoves);
    setResigned(false);
    setPromotion(null);
    setError('');
    setThinking(false);
    setLastSearch(null);
  };

  const pgn = () => {
    const game = replay(moves);
    game.header('Event', 'ChessTutor vs Stockfish', 'Site', 'ChessTutor',
      'White', session.color === 'w' ? 'You' : opponentName(session.level),
      'Black', session.color === 'b' ? 'You' : opponentName(session.level),
      'Result', end?.result || '*');
    if (session.level !== 'max') game.header(session.color === 'w' ? 'BlackElo' : 'WhiteElo', session.level);
    return game.pgn();
  };

  const download = () => {
    const url = URL.createObjectURL(new Blob([pgn()], { type: 'application/x-chess-pgn' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = `chesstutor-stockfish-${session.level}.pgn`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  return (
    <main className="workspace-layout mx-auto w-full" data-testid="ai-play">
      <div ref={containerRef} className="board-column min-w-0 flex flex-col items-center gap-3">
        <div className="flex w-full max-w-[760px] items-center justify-between rounded-xl border border-[#38352f] bg-[#22201c] p-3">
          <span className="font-bold">{session ? opponentName(session.level) : 'Choose your opponent'}</span>
          <span className="text-xs text-gray-400">{session ? `You play ${session.color === 'w' ? 'White' : 'Black'}` : 'Untimed practice'}</span>
        </div>
        <ChessBoard key={session?.id || 'setup'} fen={board.fen()} lastMoveUci={moves.at(-1)}
          showBestMoveArrow={false} showPlayedMoveArrow={false} flipped={flipped} theme={settings.theme}
          isInteractive={humanTurn && !promotion} onMakeMove={makeMove} size={fittedBoardSize} onResize={onResize} />
        <div className="flex w-full max-w-[760px] items-center justify-between gap-3">
          <p role="status" data-testid="ai-status" className="font-bold text-[#a9d777]">
            {end ? `${end.message} ${end.result}` : !session ? 'Select a level and start a game.' : error ? 'Engine paused. Retry to continue.' : humanTurn ? `${board.isCheck() ? 'Check! ' : ''}Your move.` : 'Stockfish is thinking…'}
          </p>
          <button className={buttonClass} onClick={() => onSetFlipped(value => !value)}>Flip board</button>
        </div>
        {promotion && (
          <div role="dialog" aria-label="Choose promotion" className="flex flex-wrap items-center gap-2 rounded-xl bg-[#282620] p-4">
            <span>Promote to:</span>
            {[['q', 'Queen'], ['r', 'Rook'], ['b', 'Bishop'], ['n', 'Knight']].map(([piece, label]) =>
              <button key={piece} className={buttonClass} onClick={() => commitMove(promotion.from, promotion.to, piece)}>{label}</button>)}
            <button className={buttonClass} onClick={() => setPromotion(null)}>Cancel</button>
          </div>
        )}
      </div>
      <div className="workspace-panel min-w-0 space-y-4">
        <section className="space-y-4 rounded-2xl border border-[#38352f] bg-[#22201c] p-5">
          <div className="flex items-center justify-between gap-3">
            <h2 className="text-xl font-black">Play against AI</h2>
            <button className="text-xs text-gray-400 hover:text-white" onClick={onClose}>Back to home</button>
          </div>
          <label className="block space-y-2"><span>Opponent strength</span>
            <select aria-label="Opponent strength" className={selectClass} value={level} onChange={e => setLevel(e.target.value)}>
              {LEVELS.map(value => <option key={value} value={value}>{value === 'max' ? 'Maximum Stockfish — #1 move' : `${value} Elo`}</option>)}
            </select>
          </label>
          <div className="ai-settings-grid grid grid-cols-2 gap-3">
            <label className="block space-y-2"><span>Play as</span>
              <select aria-label="Play as" className={selectClass} value={side} onChange={e => setSide(e.target.value)}>
                <option value="white">White</option><option value="black">Black</option><option value="random">Random</option>
              </select>
            </label>
            <label className="block space-y-2"><span>Think time / move</span>
              <select aria-label="Think time per move" className={selectClass} value={thinkTime} onChange={e => setThinkTime(Number(e.target.value))}>
                {[1, 3, 5, 10, 30].map(seconds => <option key={seconds} value={seconds}>{seconds} {seconds === 1 ? 'second' : 'seconds'}</option>)}
              </select>
            </label>
          </div>
          <p className="text-xs leading-relaxed text-gray-400">
            Elo levels are Stockfish strength targets, not verified Chess.com or FIDE ratings.
            Maximum uses full strength and always plays the #1 move from its search. More time can change that move.
            Draws by repetition or the fifty-move rule are claimed automatically once reached.
          </p>
          <button className="w-full rounded-xl bg-[#81b64c] p-3 font-black text-black hover:bg-[#a0cf69]" onClick={startGame}>
            {session ? 'Start new game' : 'Start game'}
          </button>
          {session && <p className="text-xs text-gray-400">Current game: {opponentName(session.level)} · {session.thinkTime}s per move. Settings apply to new games.</p>}
          {lastSearch?.rank === 1 && <p className="text-xs text-[#a9d777]">Last reply: {lastSearch.san} · Rank #1 · Depth {lastSearch.depth ?? '—'}</p>}
          {error && <div role="alert" className="space-y-2 rounded-xl border border-red-800 bg-red-950/30 p-3 text-sm text-red-200">
            <p>{error}</p><button className={buttonClass} onClick={() => setRetry(value => value + 1)}>Retry engine</button>
          </div>}
        </section>
        {session && <section className="space-y-4 rounded-2xl border border-[#38352f] bg-[#22201c] p-5">
          <div className="flex flex-wrap gap-2">
            <button className={buttonClass} disabled={!history.some(move => move.color === session.color)} onClick={undo}>Undo turn</button>
            <button className={buttonClass} disabled={!!end} onClick={() => { setResigned(true); setThinking(false); setPromotion(null); setError(''); }}>Resign</button>
            <button className={buttonClass} onClick={download}>Download PGN</button>
            <button className={buttonClass} disabled={!moves.length || thinking} onClick={() => onReview(pgn())}>Review game</button>
          </div>
          <h3 className="font-bold">Moves</h3>
          <div data-testid="ai-moves" className="max-h-80 space-y-1 overflow-y-auto font-mono text-sm">
            {Array.from({ length: Math.ceil(history.length / 2) }, (_, index) => <div key={index} className="grid grid-cols-[3rem_1fr_1fr] rounded-lg bg-[#181714] px-3 py-2">
              <span className="text-gray-500">{index + 1}.</span><span>{history[index * 2]?.san}</span><span>{history[index * 2 + 1]?.san}</span>
            </div>)}
            {!moves.length && <p className="text-gray-500">No moves yet.</p>}
          </div>
        </section>}
      </div>
    </main>
  );
}
