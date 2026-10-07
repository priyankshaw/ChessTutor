import React, { useEffect, useRef } from 'react';
import { ChevronFirst, ChevronLast, ChevronLeft, ChevronRight, Play, Pause, ThumbsUp } from 'lucide-react';

export default function MoveList({
  positions = [],
  currentIndex,
  onSelectIndex,
  onPrev,
  onNext,
  onFirst,
  onLast,
  isVariationActive = false,
  isPlaying,
  onTogglePlay
}) {
  const activeRef = useRef(null);
  const listRef = useRef(null);

  useEffect(() => {
    if (activeRef.current && listRef.current) {
      const list = listRef.current;
      const row = activeRef.current.getBoundingClientRect();
      const viewport = list.getBoundingClientRect();
      const offset = row.top < viewport.top ? row.top - viewport.top - 6
        : row.bottom > viewport.bottom ? row.bottom - viewport.bottom + 6 : 0;
      if (offset) list.scrollBy({ top: offset, behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth' });
    }
  }, [currentIndex]);

  // Group positions into pairs sequentially
  const moveRows = [];
  let currentRow = null;

  positions.forEach((pos, idx) => {
    const moveNum = pos.move_number || (Math.floor(idx / 2) + 1);
    const item = { ...pos, index: idx };

    if (pos.color === 'white') {
      currentRow = { id: `row-${moveNum}-${idx}`, moveNumber: moveNum, white: item, black: null };
      moveRows.push(currentRow);
    } else {
      // Black move
      if (currentRow && !currentRow.black && currentRow.moveNumber === moveNum) {
        currentRow.black = item;
      } else {
        currentRow = { id: `row-${moveNum}-${idx}`, moveNumber: moveNum, white: null, black: item };
        moveRows.push(currentRow);
      }
    }
  });

  return (
    <div data-testid="move-list" className="flex flex-col bg-[#262421] rounded-2xl border border-[#3d3a34] overflow-hidden shadow-lg h-[310px] shrink-0">
      {/* Move list title */}
      <div className="shrink-0 flex items-center justify-between px-4 py-3 bg-[#1e1d1a] border-b border-[#3d3a34]">
        <div className="flex items-center gap-2">
          <span className="text-xs font-bold text-gray-300 uppercase tracking-wider">
            Moves & Review ({positions.length} plies)
          </span>
          {isVariationActive && (
            <span className="text-[10px] font-black uppercase px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-300 border border-amber-500/40">
              ⚡ Variation
            </span>
          )}
        </div>
      </div>

      {/* Scrollable list */}
      <div ref={listRef} className="flex-1 min-h-0 overflow-y-auto p-2 space-y-0.5 text-xs font-medium">
        {moveRows.map((row) => (
          <div key={row.id || row.moveNumber} className="grid grid-cols-12 gap-1 items-center px-1.5 py-1 rounded hover:bg-black/20">
            {/* Move Number */}
            <span className="col-span-2 text-gray-500 font-mono text-center">
              {row.moveNumber}.
            </span>

            {/* White Move */}
            {row.white ? (
              <button
                ref={currentIndex === row.white.index ? activeRef : null}
                onClick={() => onSelectIndex(row.white.index)}
                className={`col-span-5 flex items-center justify-between px-2 py-1 rounded transition-colors text-left ${
                  currentIndex === row.white.index
                    ? 'bg-[#3b3834] font-bold text-white ring-1 ring-[#81b64c]'
                    : 'text-gray-300 hover:bg-[#312e2b]'
                }`}
              >
                <div className="flex items-center gap-1 truncate">
                  {row.white.isVariation && (
                    <span className="text-[10px] text-amber-400 font-mono font-bold" title="Variation move">⚡</span>
                  )}
                  <span>{row.white.san}</span>
                </div>
                <span
                  className="inline-flex items-center justify-center w-5 h-5 rounded-full text-[10px] font-black text-white shrink-0 ml-1 shadow-sm"
                  style={{ backgroundColor: row.white.classification?.color || '#81b64c' }}
                  title={row.white.classification?.name}
                >
                  {row.white.classification?.classification === 'excellent' || row.white.classification?.symbol === '👍' ? (
                    <ThumbsUp className="w-3 h-3 text-white fill-white" />
                  ) : (
                    row.white.classification?.symbol
                  )}
                </span>
              </button>
            ) : (
              <div className="col-span-5 px-2 py-1 text-gray-600 font-mono select-none">...</div>
            )}

            {/* Black Move */}
            {row.black ? (
              <button
                ref={currentIndex === row.black.index ? activeRef : null}
                onClick={() => onSelectIndex(row.black.index)}
                className={`col-span-5 flex items-center justify-between px-2 py-1 rounded transition-colors text-left ${
                  currentIndex === row.black.index
                    ? 'bg-[#3b3834] font-bold text-white ring-1 ring-[#81b64c]'
                    : 'text-gray-300 hover:bg-[#312e2b]'
                }`}
              >
                <div className="flex items-center gap-1 truncate">
                  {row.black.isVariation && (
                    <span className="text-[10px] text-amber-400 font-mono font-bold" title="Variation move">⚡</span>
                  )}
                  <span>{row.black.san}</span>
                </div>
                <span
                  className="inline-flex items-center justify-center w-5 h-5 rounded-full text-[10px] font-black text-white shrink-0 ml-1 shadow-sm"
                  style={{ backgroundColor: row.black.classification?.color || '#81b64c' }}
                  title={row.black.classification?.name}
                >
                  {row.black.classification?.classification === 'excellent' || row.black.classification?.symbol === '👍' ? (
                    <ThumbsUp className="w-3 h-3 text-white fill-white" />
                  ) : (
                    row.black.classification?.symbol
                  )}
                </span>
              </button>
            ) : (
              <div className="col-span-5" />
            )}
          </div>
        ))}
      </div>

      {/* Step Navigation Controls */}
      <div data-testid="move-controls" className="shrink-0 flex items-center justify-center gap-2 p-3 bg-[#1e1d1a] border-t border-[#3d3a34]">
        <button
          onClick={() => onFirst ? onFirst() : onSelectIndex(0)}
          disabled={!isVariationActive && currentIndex < 0}
          className="p-2 rounded hover:bg-[#312e2b] disabled:opacity-30 disabled:hover:bg-transparent text-gray-300 transition-colors"
          title="First Move (Up Arrow)"
        >
          <ChevronFirst className="w-4 h-4" />
        </button>

        <button
          onClick={() => onPrev ? onPrev() : onSelectIndex(Math.max(0, currentIndex - 1))}
          disabled={!isVariationActive && currentIndex <= -1}
          className="p-2 rounded hover:bg-[#312e2b] disabled:opacity-30 disabled:hover:bg-transparent text-gray-300 transition-colors"
          title="Previous Move (Left Arrow)"
        >
          <ChevronLeft className="w-4 h-4" />
        </button>

        <button
          onClick={onTogglePlay}
          className="px-3 py-1.5 rounded-lg bg-[#81b64c] hover:bg-[#72a142] text-black font-bold flex items-center gap-1.5 shadow active:scale-95 transition-all"
          title="Auto Play / Pause (Space)"
        >
          {isPlaying ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4 fill-black" />}
        </button>

        <button
          onClick={() => onNext ? onNext() : onSelectIndex(Math.min(positions.length - 1, currentIndex + 1))}
          disabled={!isVariationActive && currentIndex >= positions.length - 1}
          className="p-2 rounded hover:bg-[#312e2b] disabled:opacity-30 disabled:hover:bg-transparent text-gray-300 transition-colors"
          title="Next Move (Right Arrow)"
        >
          <ChevronRight className="w-4 h-4" />
        </button>

        <button
          onClick={() => onLast ? onLast() : onSelectIndex(positions.length - 1)}
          disabled={!isVariationActive && currentIndex >= positions.length - 1}
          className="p-2 rounded hover:bg-[#312e2b] disabled:opacity-30 disabled:hover:bg-transparent text-gray-300 transition-colors"
          title="Last Move (Down Arrow)"
        >
          <ChevronLast className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
}
