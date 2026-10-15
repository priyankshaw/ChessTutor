import React, { useState, useEffect } from 'react';
import { BookOpen, Search, X, ChevronLeft, ChevronRight, RotateCcw, ArrowUpDown, List, Play } from 'lucide-react';
import { API_BASE } from '../config';

const SIDES = [
  { id: 'both', label: 'Both' },
  { id: 'white', label: 'White' },
  { id: 'black', label: 'Black' }
];

const OPPONENT_DELAY_MS = 500;

async function readOpeningResponse(response) {
  if (!response.ok) {
    const failure = await response.json().catch(() => ({}));
    throw new Error(failure.detail || 'Opening data could not be loaded.');
  }
  return response.json();
}

/**
 * Opening Explorer.
 *  1. Directory: all main lines, filtered by the side you want to learn.
 *  2. Line view: step forward/back through a line. When you play your own move,
 *     the opponent answers with the most popular book move (unless side = Both).
 */
export default function OpeningExplorer({
  moves = [],
  index = 0,
  perspective = 'both',
  onPerspective,
  flipped = false,
  onFlip,
  onPlaySan,
  onGoTo,
  onReset,
  onLoadLine,
  onHoverMove,
  onLeaveMove,
  onClose
}) {
  const [view, setView] = useState(moves.length > 0 ? 'line' : 'directory');
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);
  const [query, setQuery] = useState('');
  const [mainLines, setMainLines] = useState([]);
  const [searchResults, setSearchResults] = useState([]);

  const shown = moves.slice(0, index);
  const key = shown.join(' ');
  const turn = index % 2 === 0 ? 'white' : 'black';
  const isUserTurn = perspective === 'both' || perspective === turn;
  const atEnd = index === moves.length;

  // Each view owns only its active request; retries cannot restart hidden work.
  useEffect(() => {
    if (view !== 'directory' || query.trim()) return;
    const ctrl = new AbortController();
    let active = true;
    setLoading(true); setError('');
    fetch(`${API_BASE}/api/openings/popular?side=${perspective}&limit=60`, { signal: ctrl.signal })
      .then(readOpeningResponse)
      .then(value => { if (active) setMainLines(value); })
      .catch(failure => { if (active && failure.name !== 'AbortError') setError(failure.message || 'Opening data could not be loaded.'); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; ctrl.abort(); };
  }, [perspective, view, query, retry]);

  useEffect(() => {
    const q = query.trim();
    if (view !== 'directory' || !q) return;
    const ctrl = new AbortController();
    let active = true;
    setLoading(true); setError(''); setSearchResults([]);
    const timer = setTimeout(() => {
      fetch(`${API_BASE}/api/openings/search?q=${encodeURIComponent(q)}&side=${perspective}&limit=30`, { signal: ctrl.signal })
        .then(readOpeningResponse)
        .then(value => { if (active) setSearchResults(value); })
        .catch(failure => { if (active && failure.name !== 'AbortError') setError(failure.message || 'Opening search could not be loaded.'); })
        .finally(() => { if (active) setLoading(false); });
    }, 200);
    return () => { active = false; clearTimeout(timer); ctrl.abort(); };
  }, [query, perspective, view, retry]);

  useEffect(() => {
    if (view !== 'line') return;
    const ctrl = new AbortController();
    let active = true;
    setLoading(true); setError('');
    fetch(`${API_BASE}/api/openings/explore`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ history_san: key ? key.split(' ') : [] }), signal: ctrl.signal,
    })
      .then(readOpeningResponse)
      .then(value => { if (active) setData(value); })
      .catch(failure => { if (active && failure.name !== 'AbortError') setError(failure.message || 'Opening moves could not be loaded.'); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; ctrl.abort(); };
  }, [key, view, retry]);

  const dataIsCurrent = !!data && data.history_san.join(' ') === key;
  const candidates = dataIsCurrent ? data.candidate_moves : [];

  // ---- Opponent replies with the most popular book move ----
  useEffect(() => {
    if (view !== 'line' || perspective === 'both' || loading || error) return;
    if (!atEnd || isUserTurn || !dataIsCurrent) return;
    const top = candidates[0];
    if (!top) return;
    const t = setTimeout(() => onPlaySan(top.san), OPPONENT_DELAY_MS);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [view, perspective, atEnd, isUserTurn, dataIsCurrent, key, loading, error]);

  const openLine = (sanList) => {
    onLoadLine(sanList);
    setQuery('');
    setView('line');
  };

  const startFromScratch = () => {
    onReset();
    setView('line');
  };

  const backToDirectory = () => {
    onReset();
    setView('directory');
  };

  const opponentThinking = !loading && !error && view === 'line' && perspective !== 'both' && atEnd && !isUserTurn && candidates.length > 0;
  const outOfBook = !loading && !error && view === 'line' && dataIsCurrent && candidates.length === 0;
  const moveNo = Math.floor(index / 2) + 1;
  const list = query.trim() ? searchResults : mainLines;

  return (
    <div className="bg-[#262421] rounded-2xl border border-[#3d3a34] shadow-2xl overflow-hidden text-gray-100">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-[#302e29] bg-[#1e1d1a]">
        <div className="flex items-center gap-2 text-sm font-black">
          <BookOpen className="w-4 h-4 text-[#d5a47e]" />
          Opening Explorer
        </div>
        {onClose && (
          <button onClick={onClose} className="p-1 rounded-lg text-gray-400 hover:text-white hover:bg-[#2c2924]" title="Close explorer">
            <X className="w-4 h-4" />
          </button>
        )}
      </div>

      {/* Side + board direction */}
      <div className="px-4 py-3 flex items-center gap-2 border-b border-[#302e29]">
        <span className="text-[11px] text-gray-400 font-bold shrink-0">Learn as</span>
        <div className="flex flex-1 bg-[#1a1916] rounded-lg p-0.5 border border-[#35322b]">
          {SIDES.map(s => (
            <button
              key={s.id}
              onClick={() => onPerspective(s.id)}
              className={`flex-1 py-1.5 text-xs font-black rounded-md transition-colors ${
                perspective === s.id ? 'bg-[#d5a47e] text-black' : 'text-gray-400 hover:text-white'
              }`}
            >
              {s.label}
            </button>
          ))}
        </div>
        <button
          onClick={onFlip}
          className={`p-2 rounded-lg border transition-colors ${
            flipped ? 'bg-[#d5a47e]/20 border-[#d5a47e]/60 text-[#d5a47e]' : 'bg-[#1a1916] border-[#35322b] text-gray-300 hover:text-white'
          }`}
          title="Flip board (F)"
        >
          <ArrowUpDown className="w-4 h-4" />
        </button>
      </div>

      {error ? <div role="alert" className="mx-4 my-3 rounded-lg border border-red-800 bg-red-950/30 p-3 text-xs text-red-200">
        <p>{error}</p><button className="mt-2 font-bold underline" onClick={() => setRetry(value => value + 1)}>Retry openings</button>
      </div> : loading && <p role="status" className="px-4 py-2 text-xs text-gray-400">Loading openings…</p>}

      {view === 'directory' ? (
        <>
          {/* Search */}
          <div className="relative px-4 pt-3">
            <Search className="w-3.5 h-3.5 text-gray-500 absolute left-7 top-1/2 translate-y-[2px]" />
            <input
              value={query}
              onChange={e => setQuery(e.target.value)}
              placeholder="Search all openings (e.g. Sicilian, C50)"
              className="w-full pl-8 pr-3 py-2 text-xs bg-[#191816] border border-[#35322b] focus:border-[#d5a47e] focus:outline-none rounded-lg text-white placeholder-gray-500"
            />
          </div>

          <div className="px-4 pt-3 pb-1 flex items-center justify-between">
            <span className="text-[10px] uppercase tracking-wider text-gray-500 font-bold">
              {query.trim() ? 'Search results' : 'Main lines'}
              {perspective !== 'both' && ` · ${perspective === 'white' ? 'White' : 'Black'} repertoire`}
            </span>
            <button onClick={startFromScratch} className="text-[11px] font-bold text-[#d5a47e] hover:underline">
              Start from scratch
            </button>
          </div>

          <div className="max-h-[460px] overflow-y-auto">
            {list.length === 0 && !loading && !error && (
              <div className="px-4 py-8 text-center text-xs text-gray-500">No openings found.</div>
            )}
            {list.map(o => (
              <button
                key={o.id + o.moves_str}
                onClick={() => openLine(o.san_list)}
                className="w-full text-left px-4 py-2.5 hover:bg-[#2c2924] border-t border-[#2a2824] group"
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <div className="text-xs font-bold text-white truncate">
                      <span className="text-[#d5a47e] font-mono mr-2">{o.eco}</span>{o.name}
                    </div>
                    <div className="text-[10px] text-gray-500 font-mono truncate">{o.moves_str}</div>
                  </div>
                  <ChevronRight className="w-4 h-4 text-gray-600 group-hover:text-[#d5a47e] shrink-0" />
                </div>
              </button>
            ))}
          </div>
        </>
      ) : (
        <>
          {/* Current line */}
          <div className="px-4 pt-3 flex items-start justify-between gap-2">
            <div className="min-w-0">
              <div className="text-[11px] text-gray-500 font-mono">{data?.opening?.eco || ''}</div>
              <div className="text-base font-black text-white leading-tight">
                {index === 0 ? 'Starting Position' : (data?.opening?.name || '…')}
              </div>
            </div>
            <button
              onClick={backToDirectory}
              className="shrink-0 flex items-center gap-1 px-2 py-1 text-[11px] font-bold rounded-md bg-[#1e1d1a] border border-[#35322b] text-gray-300 hover:text-white"
            >
              <List className="w-3 h-3" /> All lines
            </button>
          </div>

          {/* Move chips */}
          <div className="px-4 pt-2 flex flex-wrap gap-x-1 gap-y-0.5 text-xs font-mono min-h-[24px]">
            {moves.length === 0 && <span className="text-gray-500">Pick a move below or play on the board.</span>}
            {moves.map((m, i) => (
              <button
                key={i}
                onClick={() => onGoTo(i + 1)}
                className={`px-1 rounded ${i + 1 === index ? 'bg-[#d5a47e] text-black font-bold' : i < index ? 'text-gray-200 hover:bg-[#2c2924]' : 'text-gray-500 hover:bg-[#2c2924]'}`}
              >
                {i % 2 === 0 && <span className="opacity-60">{i / 2 + 1}.</span>}{m}
              </button>
            ))}
          </div>

          {/* Back / Forward */}
          <div className="px-4 py-3 flex items-center gap-2 border-b border-[#302e29]">
            <button
              onClick={() => onGoTo(index - 1)}
              disabled={index === 0}
              className="flex-1 flex items-center justify-center gap-1 py-2 text-xs font-black rounded-lg bg-[#1e1d1a] border border-[#35322b] text-gray-200 hover:border-[#d5a47e]/60 disabled:opacity-30 disabled:hover:border-[#35322b]"
              title="Back (←)"
            >
              <ChevronLeft className="w-4 h-4" /> Back
            </button>
            <button
              onClick={() => onGoTo(index + 1)}
              disabled={index >= moves.length}
              className="flex-1 flex items-center justify-center gap-1 py-2 text-xs font-black rounded-lg bg-[#d5a47e] text-black hover:bg-[#c2936f] disabled:opacity-30"
              title="Forward (→)"
            >
              Forward <ChevronRight className="w-4 h-4" />
            </button>
            <button
              onClick={onReset}
              disabled={moves.length === 0}
              className="p-2 rounded-lg bg-[#1e1d1a] border border-[#35322b] text-gray-300 hover:text-white disabled:opacity-30"
              title="Clear line"
            >
              <RotateCcw className="w-4 h-4" />
            </button>
          </div>

          {/* Book moves */}
          <div className="px-4 py-2 flex items-center justify-between">
            <span className="text-[10px] uppercase tracking-wider text-gray-500 font-bold">
              {isUserTurn ? 'Your move — book options' : "Opponent's move"}
            </span>
            <span className="text-[10px] uppercase tracking-wider text-gray-500 font-bold">Popularity</span>
          </div>

          <div className={`max-h-[360px] overflow-y-auto transition-opacity ${loading ? 'opacity-60' : ''}`}>
            {outOfBook && (
              <div className="px-4 py-8 text-center text-xs text-gray-500">Out of book — no theory moves here.</div>
            )}
            {candidates.map((m, i) => (
              <button
                key={m.san}
                disabled={!isUserTurn}
                onClick={() => onPlaySan(m.san)}
                onMouseEnter={() => onHoverMove?.(m.from_square, m.to_square)}
                onMouseLeave={() => onLeaveMove?.()}
                className="w-full grid grid-cols-[64px_1fr_96px] items-center px-4 py-2 text-left hover:bg-[#2c2924] disabled:hover:bg-transparent disabled:cursor-default border-t border-[#2a2824]"
              >
                <span className="text-sm font-black font-mono text-white">
                  <span className="text-gray-500 text-xs">{turn === 'white' ? `${moveNo}.` : `${moveNo}…`}</span>{m.san}
                </span>
                <span className="text-xs text-gray-300 truncate pr-2" title={m.variation_name}>
                  {m.variation_name}
                  {i === 0 && <span className="ml-1.5 text-[9px] font-black text-[#d5a47e]">MOST PLAYED</span>}
                </span>
                <span className="flex items-center gap-2 justify-end">
                  <span className="flex-1 h-1.5 rounded-full bg-[#1a1916] overflow-hidden">
                    <span className="block h-full bg-[#d5a47e]" style={{ width: `${Math.max(3, m.popularity_pct)}%` }} />
                  </span>
                  <span className="text-[10px] font-mono text-gray-400 w-9 text-right">{Math.round(m.popularity_pct)}%</span>
                </span>
              </button>
            ))}
          </div>

          {opponentThinking && (
            <div className="px-4 py-2 text-[11px] text-[#d5a47e] border-t border-[#302e29] flex items-center gap-2">
              <Play className="w-3 h-3" /> Opponent plays the most popular move…
            </div>
          )}
        </>
      )}

      <div className="px-4 py-2 text-[10px] text-gray-500 border-t border-[#302e29]">
        {perspective === 'both'
          ? 'Both sides: you move for White and Black.'
          : `You play ${perspective}. The opponent replies with the most popular book move.`}
      </div>
    </div>
  );
}
