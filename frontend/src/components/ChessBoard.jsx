import React, { useMemo, useState, useEffect } from 'react';
import { BookOpen, Star, ThumbsUp } from 'lucide-react';
import { Chess } from 'chess.js';
import { ChessPiece } from '../utils/pieces';
import { ARROW_COLORS } from '../utils/boardArrows';

const FILES = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h'];
const RANKS = ['8', '7', '6', '5', '4', '3', '2', '1'];

const THEMES = {
  green: {
    dark: 'bg-[#769656]',
    light: 'bg-[#eeeed2]',
    textDark: 'text-[#eeeed2]',
    textLight: 'text-[#769656]'
  },
  wood: {
    dark: 'bg-[#b58863]',
    light: 'bg-[#f0d9b5]',
    textDark: 'text-[#f0d9b5]',
    textLight: 'text-[#b58863]'
  },
  ocean: {
    dark: 'bg-[#4a75a0]',
    light: 'bg-[#d1e1f0]',
    textDark: 'text-[#d1e1f0]',
    textLight: 'text-[#4a75a0]'
  }
};

function squareToCoords(sq, flipped = false) {
  if (!sq || sq.length < 2) return null;
  let fileIdx = FILES.indexOf(sq[0].toLowerCase());
  let rankIdx = RANKS.indexOf(sq[1]);
  if (fileIdx === -1 || rankIdx === -1) return null;

  if (flipped) {
    fileIdx = 7 - fileIdx;
    rankIdx = 7 - rankIdx;
  }
  return { col: fileIdx, row: rankIdx };
}

function BoardArrow({ from, to, kind = 'preview', label, color = ARROW_COLORS[kind], opacity = 0.88, flipped = false, strokeWidth = 14, isDashed = false }) {
  const fromCoord = squareToCoords(from, flipped);
  const toCoord = squareToCoords(to, flipped);

  if (!fromCoord || !toCoord) return null;

  const squareSize = 100;
  const x1 = fromCoord.col * squareSize + squareSize / 2;
  const y1 = fromCoord.row * squareSize + squareSize / 2;
  const x2 = toCoord.col * squareSize + squareSize / 2;
  const y2 = toCoord.row * squareSize + squareSize / 2;

  const dx = x2 - x1;
  const dy = y2 - y1;
  const length = Math.hypot(dx, dy);
  if (length === 0) return null;

  const shortenHead = 24;
  const endX = x2 - (dx / length) * shortenHead;
  const endY = y2 - (dy / length) * shortenHead;

  const arrowId = `arrowhead-${color.replace('#', '')}-${isDashed ? 'dashed' : 'solid'}`;

  return (
    <g opacity={opacity} data-arrow-kind={kind} data-from={from} data-to={to} role="img" aria-label={label}>
      {label && <title>{label}</title>}
      <defs>
        <marker
          id={arrowId}
          markerWidth="5"
          markerHeight="5"
          refX="2.5"
          refY="2.5"
          orient="auto"
        >
          <polygon points="0,0 5,2.5 0,5" fill={color} />
        </marker>
      </defs>
      <line
        x1={x1}
        y1={y1}
        x2={endX}
        y2={endY}
        stroke={color}
        strokeWidth={strokeWidth}
        strokeLinecap="round"
        strokeDasharray={isDashed ? "8 6" : "none"}
        markerEnd={`url(#${arrowId})`}
      />
    </g>
  );
}

export default function ChessBoard({
  fen,
  lastMoveUci,
  bestMoveUci,
  threatMove,
  classification,
  showBestMoveArrow = true,
  showPlayedMoveArrow = true,
  showThreatMoveArrow = true,
  previewArrows = [],
  flipped = false,
  theme = 'green',
  isInteractive = true,
  onMakeMove,
  size = 560,
  onResize
}) {
  const [selectedSquare, setSelectedSquare] = useState(null);
  const [draggedSquare, setDraggedSquare] = useState(null);
  const [animatingMove, setAnimatingMove] = useState(null);

  const themeColors = THEMES[theme] || THEMES.green;

  // Compute legal destination squares for the selected square
  const legalDestinations = useMemo(() => {
    if (!fen || !selectedSquare || !isInteractive) return [];
    try {
      const chess = new Chess(fen);
      const moves = chess.moves({ square: selectedSquare, verbose: true });
      return moves.map(m => m.to);
    } catch {
      return [];
    }
  }, [fen, selectedSquare, isInteractive]);

  // 8x8 Board Matrix
  const boardGrid = useMemo(() => {
    const grid = Array(8).fill(null).map(() => Array(8).fill(null));
    if (!fen) return grid;

    const parts = fen.split(' ')[0].split('/');
    parts.forEach((rankStr, rIdx) => {
      let cIdx = 0;
      for (const char of rankStr) {
        if (/\d/.test(char)) {
          cIdx += parseInt(char, 10);
        } else {
          const color = char === char.toUpperCase() ? 'w' : 'b';
          grid[rIdx][cIdx] = { piece: char.toLowerCase(), color };
          cIdx++;
        }
      }
    });

    return grid;
  }, [fen]);

  const lastMoveFrom = lastMoveUci ? lastMoveUci.substring(0, 2) : null;
  const lastMoveTo = lastMoveUci ? lastMoveUci.substring(2, 4) : null;

  const bestMoveFrom = bestMoveUci ? bestMoveUci.substring(0, 2) : null;
  const bestMoveTo = bestMoveUci ? bestMoveUci.substring(2, 4) : null;

  const classificationColor = classification?.color || '#81b64c';
  const classificationSymbol = classification?.symbol;
  const showAutomaticArrows = !['book', 'best', 'great', 'brilliant'].includes(classification?.classification);

  // 200ms Smooth Slide Animation when last move changes
  useEffect(() => {
    if (lastMoveFrom && lastMoveTo) {
      const fromC = squareToCoords(lastMoveFrom, flipped);
      const toC = squareToCoords(lastMoveTo, flipped);
      if (fromC && toC) {
        const dx = (fromC.col - toC.col) * 100;
        const dy = (fromC.row - toC.row) * 100;
        setAnimatingMove({ toSq: lastMoveTo, dx, dy, active: true });
        
        // Trigger transform slide to 0,0
        const frame = requestAnimationFrame(() => {
          setAnimatingMove(prev => prev ? { ...prev, active: false } : null);
        });
        const timer = setTimeout(() => {
          setAnimatingMove(null);
        }, 220);

        return () => {
          cancelAnimationFrame(frame);
          clearTimeout(timer);
        };
      }
    } else {
      setAnimatingMove(null);
    }
  }, [lastMoveUci, flipped]);

  // Click handling
  const handleSquareClick = (sq) => {
    if (!isInteractive) return;

    if (!selectedSquare) {
      const coords = squareToCoords(sq, false);
      if (coords && boardGrid[coords.row][coords.col]) {
        setSelectedSquare(sq);
      }
    } else {
      if (selectedSquare === sq) {
        setSelectedSquare(null);
      } else {
        const coords = squareToCoords(sq, false);
        const selCoords = squareToCoords(selectedSquare, false);
        const pieceAtSq = coords ? boardGrid[coords.row][coords.col] : null;
        const selPiece = selCoords ? boardGrid[selCoords.row][selCoords.col] : null;

        // If clicking another piece of the same color, switch selected square
        if (pieceAtSq && selPiece && pieceAtSq.color === selPiece.color) {
          setSelectedSquare(sq);
        } else {
          if (onMakeMove) {
            onMakeMove(selectedSquare, sq);
          }
          setSelectedSquare(null);
        }
      }
    }
  };

  // Drag & Drop
  const handleDragStart = (e, sq) => {
    if (!isInteractive) return;
    setDraggedSquare(sq);
    setSelectedSquare(sq);
    e.dataTransfer.setData('text/plain', sq);
    e.dataTransfer.effectAllowed = 'move';
  };

  const handleDragOver = (e) => {
    if (!isInteractive) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = 'move';
  };

  const handleDrop = (e, toSq) => {
    if (!isInteractive || !draggedSquare) return;
    e.preventDefault();
    e.stopPropagation();
    const from = draggedSquare;
    setDraggedSquare(null);
    setSelectedSquare(null);
    if (from !== toSq && onMakeMove) {
      onMakeMove(from, toSq);
    }
  };

  const handleDragEnd = () => {
    setDraggedSquare(null);
  };

  const handleResizeStart = (e) => {
    e.preventDefault();
    e.stopPropagation();
    const startX = e.clientX;
    const startSize = size;

    const onPointerMove = (moveEvent) => {
      const delta = moveEvent.clientX - startX;
      const newSize = Math.max(380, Math.min(820, startSize + delta));
      if (onResize) onResize(Math.round(newSize));
    };

    const onPointerUp = () => {
      window.removeEventListener('pointermove', onPointerMove);
      window.removeEventListener('pointerup', onPointerUp);
    };

    window.addEventListener('pointermove', onPointerMove);
    window.addEventListener('pointerup', onPointerUp);
  };

  return (
    <div
      style={{ width: `${size}px`, maxWidth: '100%', aspectRatio: '1 / 1', '--board-square-size': `${size / 8}px` }}
      data-testid="chess-board"
      className="relative aspect-square select-none rounded-2xl shadow-2xl overflow-hidden border-4 border-[#272522] shrink-0"
    >
      {/* 8x8 Grid Squares */}
      <div className="grid grid-cols-8 grid-rows-8 w-full h-full">
        {Array(8).fill(null).map((_, rIdx) => {
          const row = flipped ? 7 - rIdx : rIdx;
          return Array(8).fill(null).map((_, cIdx) => {
            const col = flipped ? 7 - cIdx : cIdx;
            const isDark = (row + col) % 2 === 1;
            const squareName = `${FILES[col]}${RANKS[row]}`;

            const isLastMoveFrom = squareName === lastMoveFrom;
            const isLastMoveTo = squareName === lastMoveTo;
            const isSelected = squareName === selectedSquare;
            const pieceData = boardGrid[row][col];

            // Slide animation calculation for piece that moved
            const isAnimatedPiece = animatingMove && animatingMove.toSq === squareName;
            const animStyle = isAnimatedPiece
              ? {
                  transform: animatingMove.active
                    ? `translate(${animatingMove.dx}%, ${animatingMove.dy}%)`
                    : 'translate(0px, 0px)',
                  transition: animatingMove.active ? 'none' : 'transform 200ms cubic-bezier(0.2, 0, 0.2, 1)'
                }
              : {};

            return (
              <div
                key={squareName}
                data-square={squareName}
                onClick={() => handleSquareClick(squareName)}
                onDragOver={handleDragOver}
                onDrop={(e) => handleDrop(e, squareName)}
                className={`relative flex items-center justify-center transition-colors duration-150 ${
                  isDark ? themeColors.dark : themeColors.light
                } ${
                  isLastMoveFrom || isLastMoveTo
                    ? 'after:absolute after:inset-0 after:bg-yellow-400 after:bg-opacity-35 pointer-events-auto'
                    : ''
                } ${isSelected ? 'ring-4 ring-inset ring-yellow-300' : ''}`}
              >
                {/* File / Rank Inset Coordinates */}
                {rIdx === 7 && (
                  <span className={`absolute bottom-0.5 right-1 text-[10px] font-black pointer-events-none select-none ${
                    isDark ? themeColors.textDark : themeColors.textLight
                  }`}>
                    {FILES[col]}
                  </span>
                )}
                {cIdx === 0 && (
                  <span className={`absolute top-0.5 left-1 text-[10px] font-black pointer-events-none select-none ${
                    isDark ? themeColors.textDark : themeColors.textLight
                  }`}>
                    {RANKS[row]}
                  </span>
                )}

                {/* Piece Image with 200ms Smooth Slide Animation */}
                {pieceData && (
                  <div
                    draggable={isInteractive}
                    onDragStart={(e) => handleDragStart(e, squareName)}
                    onDragEnd={handleDragEnd}
                    style={animStyle}
                    className={`board-piece z-10 w-[88%] h-[88%] flex items-center justify-center filter drop-shadow-[0_4px_5px_rgba(0,0,0,0.38)] transition-all ${
                      isInteractive ? 'cursor-grab active:cursor-grabbing hover:scale-105' : ''
                    } ${draggedSquare === squareName ? 'opacity-25 scale-95' : ''}`}
                  >
                    <ChessPiece piece={pieceData.piece} color={pieceData.color} className="w-full h-full pointer-events-none" />
                  </div>
                )}

                {/* Legal Move Indicator (Dot for empty square, ring for captures) */}
                {legalDestinations.includes(squareName) && (
                  <div
                    className={`absolute z-20 pointer-events-none transition-all ${
                      pieceData
                        ? 'inset-1 ring-4 ring-black/35 rounded-none ring-inset'
                        : 'w-3.5 h-3.5 bg-black/30 rounded-full shadow-sm'
                    }`}
                  />
                )}

                {/* Floating Move Badge on Destination Square */}
                {isLastMoveTo && classificationSymbol && (
                  <div
                    data-testid="board-move-badge"
                    className="board-move-badge absolute -top-1 -right-1 z-30 flex items-center justify-center w-6 h-6 rounded-full text-white font-black text-[11px] shadow-2xl ring-2 ring-[#161512] animate-in zoom-in-75 duration-200"
                    style={{ backgroundColor: classificationColor }}
                    title={classification?.name}
                  >
                    {classification?.classification === 'book' ? (
                      <BookOpen className="board-badge-icon w-3.5 h-3.5" />
                    ) : classification?.classification === 'best' ? (
                      <Star className="board-badge-icon w-3.5 h-3.5 fill-white" />
                    ) : classification?.classification === 'excellent' || classificationSymbol === '👍' ? (
                      <ThumbsUp className="board-badge-icon w-3.5 h-3.5 text-white fill-white" />
                    ) : (
                      classificationSymbol
                    )}
                  </div>
                )}
              </div>
            );
          });
        })}
      </div>

      {/* SVG Layer for Best Move & Refutation Arrows */}
      <svg
        viewBox="0 0 800 800"
        className="board-arrows absolute inset-0 w-full h-full pointer-events-none z-20"
      >
        {/* Played move arrow */}
        {showAutomaticArrows && showPlayedMoveArrow && lastMoveFrom && lastMoveTo && (!showBestMoveArrow || lastMoveFrom !== bestMoveFrom || lastMoveTo !== bestMoveTo) && (
          <BoardArrow
            from={lastMoveFrom}
            to={lastMoveTo}
            kind="played"
            label="Played move"
            strokeWidth={13}
            opacity={0.85}
            flipped={flipped}
          />
        )}

        {/* Engine best move arrow */}
        {showAutomaticArrows && showBestMoveArrow && bestMoveFrom && bestMoveTo && (
          <BoardArrow
            from={bestMoveFrom}
            to={bestMoveTo}
            kind="best"
            label="Engine best move"
            strokeWidth={15}
            opacity={0.75}
            flipped={flipped}
          />
        )}

        {/* Legal tactical reply to the played move, not necessarily the recorded reply. */}
        {showAutomaticArrows && showThreatMoveArrow && threatMove && (
          <BoardArrow
            from={threatMove.from}
            to={threatMove.to}
            kind="threat"
            label={`Possible opponent reply: ${threatMove.san}`}
            strokeWidth={12}
            opacity={0.94}
            flipped={flipped}
            isDashed
          />
        )}

        {/* Preview / Ghost arrows for continuation lines */}
        {previewArrows.map((arr, i) => (
          <BoardArrow
            key={i}
            from={arr.from}
            to={arr.to}
            kind={arr.kind || 'preview'}
            color={arr.kind ? ARROW_COLORS[arr.kind] : arr.color || ARROW_COLORS.preview}
            label={arr.kind === 'best' ? 'Engine best move' : 'Line preview'}
            strokeWidth={12}
            opacity={0.85}
            flipped={flipped}
            isDashed={arr.isDashed}
          />
        ))}
      </svg>

      {/* Drag Resize Handle */}
      {onResize && (
        <div
          onPointerDown={handleResizeStart}
          className="absolute bottom-1 right-1 z-40 p-1.5 cursor-nwse-resize opacity-60 hover:opacity-100 transition-opacity bg-black/70 hover:bg-black/90 rounded text-gray-300 shadow-md select-none touch-none"
          title="Drag to resize chessboard"
        >
          <svg width="12" height="12" viewBox="0 0 12 12" fill="currentColor">
            <circle cx="10" cy="10" r="1.3" />
            <circle cx="10" cy="6" r="1.3" />
            <circle cx="6" cy="10" r="1.3" />
            <circle cx="10" cy="2" r="1.3" />
            <circle cx="6" cy="6" r="1.3" />
            <circle cx="2" cy="10" r="1.3" />
          </svg>
        </div>
      )}
    </div>
  );
}
