import React from 'react';
import { ChessPiece } from '../utils/pieces';
import { User } from 'lucide-react';

export default function PlayerBar({
  name = 'Player',
  rating = '',
  color = 'white', // 'white' | 'black'
  capturedPieces = [], // Array of piece chars: 'p', 'n', 'b', 'r', 'q'
  advantage = 0, // Material diff (+N)
  isToMove = false,
  title = ''
}) {
  const isWhite = color === 'white';
  const capturedColor = isWhite ? 'black' : 'white';

  return (
    <div className={`flex items-center justify-between px-3.5 py-2 rounded-2xl border transition-all duration-300 select-none shadow-md ${
      isToMove 
        ? 'bg-gradient-to-r from-[#282520] via-[#211f1a] to-[#1a1916] border-[#81b64c]/70 shadow-[#81b64c]/10 ring-1 ring-[#81b64c]/30' 
        : 'bg-gradient-to-r from-[#1e1d1a] via-[#1a1916] to-[#151412] border-[#36332c]'
    }`}>
      {/* Left-to-Right Stream: Avatar -> Name -> Rating -> Captured Pieces -> Material Badge (+N) */}
      <div className="flex items-center gap-2.5 min-w-0 flex-1 overflow-hidden">
        {/* Player Avatar */}
        <div className={`relative flex items-center justify-center w-8 h-8 rounded-xl border text-xs font-black shrink-0 transition-all ${
          isWhite 
            ? 'bg-gradient-to-br from-white via-gray-100 to-gray-300 text-gray-900 border-white/80 shadow' 
            : 'bg-gradient-to-br from-neutral-700 via-neutral-850 to-neutral-950 text-gray-100 border-neutral-600 shadow'
        }`}>
          <User className="w-4 h-4" />
          {isToMove && (
            <span className="absolute -top-1 -right-1 w-3 h-3 rounded-full bg-[#81b64c] border-2 border-[#161512] shadow-sm animate-pulse" />
          )}
        </div>

        {/* Player Name & Badges */}
        <div className="flex items-center gap-1.5 shrink-0 max-w-[140px] sm:max-w-[190px] truncate">
          <span className="player-name text-xs font-black tracking-tight text-gray-100 truncate" title={name}>
            {name}
          </span>
          {rating && (
            <span className="player-rating text-[10px] font-mono font-semibold text-gray-400 bg-black/40 px-1.5 py-0.5 rounded border border-[#383530]">
              {rating}
            </span>
          )}
          {title && (
            <span className="text-[9px] font-black uppercase text-amber-400 bg-amber-950/70 px-1.5 py-0.2 rounded border border-amber-700/50">
              {title}
            </span>
          )}
        </div>

        {/* Subtle Vertical Divider */}
        {capturedPieces.length > 0 && (
          <div className="h-4 w-px bg-white/10 shrink-0 mx-1" />
        )}

        {/* Captured Pieces Tray: Slides rightwards as more pieces are captured! */}
        <div className="flex items-center min-w-0 py-0.5 overflow-x-auto no-scrollbar">
          <div className="flex items-center -space-x-2 shrink-0">
            {capturedPieces.map((p, i) => (
              <div 
                key={`${p}-${i}`} 
                style={{ 
                  zIndex: i + 1,
                  transitionDelay: `${Math.min(i * 25, 250)}ms`
                }}
                className="w-5.5 h-5.5 shrink-0 transition-all duration-300 ease-out transform hover:scale-135 hover:-translate-y-1 hover:z-30 filter drop-shadow cursor-pointer animate-in fade-in slide-in-from-left-2"
                title={`Captured enemy ${p.toUpperCase()}`}
              >
                <ChessPiece piece={p} color={capturedColor} className="w-full h-full" />
              </div>
            ))}
          </div>

          {/* Material Advantage Badge (+N): Anchored right after the pieces and moves rightward! */}
          {advantage > 0 && (
            <span className="ml-2.5 text-[11px] font-mono font-black text-[#81b64c] bg-[#81b64c]/15 px-2 py-0.5 rounded-md border border-[#81b64c]/30 shadow-sm shrink-0 transition-all duration-300 animate-in fade-in zoom-in-95">
              +{advantage}
            </span>
          )}
        </div>
      </div>

      {/* Right Side: Turn Indicator Status Badge */}
      <div className="shrink-0 pl-3">
        {isToMove ? (
          <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[#81b64c]/15 border border-[#81b64c]/30 text-[#81b64c] text-[10px] font-black uppercase tracking-wider shadow-sm animate-pulse">
            <span className="w-1.5 h-1.5 rounded-full bg-[#81b64c]" />
            To Move
          </div>
        ) : (
          <div className="text-[10px] font-semibold text-gray-500 font-mono px-2 py-0.5 rounded-full bg-black/20 border border-white/5">
            {isWhite ? 'White' : 'Black'}
          </div>
        )}
      </div>
    </div>
  );
}
