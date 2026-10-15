import React, { useMemo, useRef, useState } from 'react';

const width = 800;
const height = 110;
const paddingX = 10;
const paddingY = 10;
const graphWidth = width - paddingX * 2;
const graphHeight = height - paddingY * 2;
const zeroY = paddingY + graphHeight / 2;
const maxEval = 8.0;

export default function EvaluationGraph({
  positions = [],
  currentIndex = -1,
  onSelectIndex
}) {
  const containerRef = useRef(null);
  const [hoverData, setHoverData] = useState(null);

  const { points, linePath, areaPath, keyDots } = useMemo(() => {
    if (!positions?.length) return { points: [], linePath: '', areaPath: '', keyDots: [] };
    // Map each position to (x, y)
    const points = positions.map((p, idx) => {
      const x = paddingX + (idx / Math.max(1, positions.length - 1)) * graphWidth;
      let evalPawns = 0.0;
      const isWhite = p.color === 'white';
      const whiteMate = p.eval?.white_mate !== undefined && p.eval?.white_mate !== null
        ? p.eval.white_mate
        : (p.eval?.mate !== null && p.eval?.mate !== undefined
            ? (isWhite ? p.eval.mate : -p.eval.mate)
            : null);

      if (whiteMate !== null && whiteMate !== undefined) {
        if (whiteMate > 0) {
          evalPawns = maxEval;
        } else if (whiteMate < 0) {
          evalPawns = -maxEval;
        } else {
          // whiteMate === 0 (delivered checkmate)
          const whiteCp = p.eval?.white_cp ?? (isWhite ? (p.eval?.cp ?? 0) : -(p.eval?.cp ?? 0));
          evalPawns = whiteCp >= 0 ? maxEval : -maxEval;
        }
      } else if (p.eval?.white_cp !== undefined && p.eval?.white_cp !== null) {
        evalPawns = p.eval.white_cp / 100.0;
      } else if (p.eval?.cp !== undefined && p.eval?.cp !== null) {
        evalPawns = isWhite ? p.eval.cp / 100.0 : -(p.eval.cp / 100.0);
      }
      const clampedEval = Math.max(-maxEval, Math.min(maxEval, evalPawns));
      // +maxEval -> top (paddingY), -maxEval -> bottom (paddingY + graphHeight)
      const y = zeroY - (clampedEval / maxEval) * (graphHeight / 2);
      return { x, y, pos: p, index: idx, evalPawns };
    });

    // Construct SVG area paths for White (above zeroY) and Black (below zeroY)
    const linePath = points.map((pt, i) => `${i === 0 ? 'M' : 'L'} ${pt.x.toFixed(1)} ${pt.y.toFixed(1)}`).join(' ');
    const areaPath = `${linePath} L ${points[points.length - 1].x.toFixed(1)} ${zeroY} L ${points[0].x.toFixed(1)} ${zeroY} Z`;

    // Filter key moments to render pins/dots
    const keyDots = points.filter(pt => {
      const c = pt.pos.classification?.classification;
      return ['brilliant', 'great', 'blunder', 'mistake', 'miss'].includes(c);
    });
    return { points, linePath, areaPath, keyDots };
  }, [positions]);

  if (!points.length) return null;

  const activePoint = points[currentIndex] || null;

  const handleMouseMove = (e) => {
    if (!containerRef.current) return;
    const rect = containerRef.current.getBoundingClientRect();
    const relX = (e.clientX - rect.left) / rect.width;
    const nearestIdx = Math.max(0, Math.min(positions.length - 1, Math.round(relX * (positions.length - 1))));
    setHoverData(points[nearestIdx]);
  };

  const handleMouseLeave = () => {
    setHoverData(null);
  };

  const handleClick = (e) => {
    if (!containerRef.current) return;
    const rect = containerRef.current.getBoundingClientRect();
    const relX = (e.clientX - rect.left) / rect.width;
    const nearestIdx = Math.max(0, Math.min(positions.length - 1, Math.round(relX * (positions.length - 1))));
    onSelectIndex(nearestIdx);
  };

  return (
    <div className="relative w-full bg-[#1e1d1a] border border-[#3d3a34] rounded-xl p-3 shadow-lg select-none">
      <div className="flex items-center justify-between mb-1.5 text-[11px] font-bold text-gray-400">
        <span className="flex items-center gap-1.5">
          <span className="w-2 h-2 rounded-full bg-[#81b64c]" />
          Advantage Chart
        </span>
        <span>
          {hoverData ? (
            <span className="text-white font-mono">
              Move {hoverData.pos.move_number} {hoverData.pos.color === 'white' ? 'White' : 'Black'} ({hoverData.pos.san}) —{' '}
              {hoverData.evalPawns > 0 ? `+${hoverData.evalPawns.toFixed(1)}` : hoverData.evalPawns.toFixed(1)}
            </span>
          ) : (
            'Click graph to jump to move'
          )}
        </span>
      </div>

      <div
        ref={containerRef}
        onMouseMove={handleMouseMove}
        onMouseLeave={handleMouseLeave}
        onClick={handleClick}
        className="relative w-full h-[85px] cursor-pointer"
      >
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="w-full h-full overflow-visible"
          preserveAspectRatio="none"
        >
          <defs>
            <linearGradient id="whiteAdvantageGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#ffffff" stopOpacity="0.4" />
              <stop offset="100%" stopColor="#ffffff" stopOpacity="0.05" />
            </linearGradient>
            <linearGradient id="blackAdvantageGrad" x1="0" y1="1" x2="0" y2="0">
              <stop offset="0%" stopColor="#262421" stopOpacity="0.8" />
              <stop offset="100%" stopColor="#262421" stopOpacity="0.2" />
            </linearGradient>
          </defs>

          {/* Zero baseline (equality) */}
          <line
            x1={paddingX}
            y1={zeroY}
            x2={width - paddingX}
            y2={zeroY}
            stroke="#47443e"
            strokeDasharray="3 3"
            strokeWidth="1.2"
          />

          {/* Area under curve */}
          <path d={areaPath} fill="url(#whiteAdvantageGrad)" />

          {/* Advantage trend line */}
          <path
            d={linePath}
            fill="none"
            stroke="#999790"
            strokeWidth="2.2"
            strokeLinejoin="round"
            strokeLinecap="round"
          />

          {/* Key moment dots (Blunders, Brilliant, Mistakes) */}
          {keyDots.map((pt) => {
            const cColor = pt.pos.classification?.color || '#81b64c';
            const isSelected = currentIndex === pt.index;
            return (
              <circle
                key={pt.index}
                cx={pt.x}
                cy={pt.y}
                r={isSelected ? 5.5 : 4}
                fill={cColor}
                stroke="#1e1d1a"
                strokeWidth="1.5"
                className="transition-all hover:scale-125"
              />
            );
          })}

          {/* Current active move cursor line */}
          {activePoint && (
            <g>
              <line
                x1={activePoint.x}
                y1={paddingY}
                x2={activePoint.x}
                y2={height - paddingY}
                stroke="#81b64c"
                strokeWidth="2"
              />
              <circle
                cx={activePoint.x}
                cy={activePoint.y}
                r="6"
                fill="#81b64c"
                stroke="#ffffff"
                strokeWidth="2"
              />
            </g>
          )}

          {/* Hover indicator line */}
          {hoverData && hoverData.index !== currentIndex && (
            <line
              x1={hoverData.x}
              y1={paddingY}
              x2={hoverData.x}
              y2={height - paddingY}
              stroke="#e5e5e5"
              strokeDasharray="2 2"
              strokeWidth="1.5"
            />
          )}
        </svg>
      </div>
    </div>
  );
}
