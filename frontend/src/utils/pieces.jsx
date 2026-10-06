import React from 'react';

// Authentic Official Chess.com Neo High-Definition Pieces (300x300 Retina PNGs)
// Identical to Chess.com's signature piece set with perfect proportions and zero clipping
export const ChessPiece = ({ piece, color, className = "w-full h-full", alt = "" }) => {
  if (!piece) return null;
  const p = piece.toLowerCase();
  const c = (color === 'w' || color === 'white') ? 'w' : 'b';
  const src = `/pieces/neo/${c}${p}.png`;

  return (
    <img
      src={src}
      alt={alt || `${c === 'w' ? 'White' : 'Black'} ${p}`}
      draggable={false}
      className={`select-none pointer-events-none object-contain filter drop-shadow-[0_2px_3px_rgba(0,0,0,0.35)] ${className}`}
      loading="eager"
    />
  );
};
