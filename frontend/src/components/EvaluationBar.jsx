import React, { useRef } from 'react';

/**
 * Calibrated Anti-Volatility Evaluation Bar (Chess.com & Lichess Mechanics)
 * Uses exact Lichess logistic sigmoid compression:
 * P(white) = 100 / (1 + exp(-0.00368208 * white_cp))
 * Clamped strictly between 3.0% and 97.0% with mate stabilization at 98.5% / 1.5%.
 */
export default function EvaluationBar({ evalData, flipped = false, height = 560, isWhite = true }) {
  const lastEvalRef = useRef({
    percent: 50.0,
    label: '0.0',
    isWhiteAdvantage: true,
    hasValidData: false
  });

  const hasData = evalData !== undefined && evalData !== null && (
    evalData.white_mate !== undefined ||
    evalData.mate !== undefined ||
    evalData.white_cp !== undefined ||
    evalData.cp !== undefined ||
    evalData.white_win_percent !== undefined
  );

  let whitePercent = 50.0;
  let displayLabel = '0.0';
  let isWhiteAdvantage = true;

  if (hasData) {
    // Normalize whiteCp: priority to evalData.white_cp, fallback to checking isWhite
    const whiteCp = evalData?.white_cp ?? (isWhite ? (evalData?.cp ?? 0) : -(evalData?.cp ?? 0));

    // Normalize whiteMate: priority to evalData.white_mate, fallback to converting side-to-move mate
    const whiteMate = evalData?.white_mate !== undefined && evalData?.white_mate !== null
      ? evalData.white_mate
      : (evalData?.mate !== null && evalData?.mate !== undefined
          ? (isWhite ? evalData.mate : -evalData.mate)
          : null);

    if (whiteMate !== null && whiteMate !== undefined) {
      if (whiteMate > 0) {
        whitePercent = Math.max(97.0, 98.5 - Math.min(6, whiteMate) * 0.2);
        displayLabel = `M${whiteMate}`;
        isWhiteAdvantage = true;
      } else if (whiteMate < 0) {
        whitePercent = Math.min(3.0, 1.5 + Math.min(6, Math.abs(whiteMate)) * 0.2);
        displayLabel = `-M${Math.abs(whiteMate)}`;
        isWhiteAdvantage = false;
      } else {
        // whiteMate === 0 (delivered checkmate)
        const isWhiteWon = whiteCp >= 0;
        whitePercent = isWhiteWon ? 98.5 : 1.5;
        displayLabel = isWhiteWon ? 'M0' : '-M0';
        isWhiteAdvantage = isWhiteWon;
      }
    } else if (evalData?.white_win_percent !== undefined && evalData?.white_win_percent !== null) {
      whitePercent = Math.max(3.0, Math.min(97.0, Number(evalData.white_win_percent)));
      const pawnsNum = Math.abs(whiteCp) < 5 ? 0 : whiteCp / 100.0;
      const pawns = Math.abs(pawnsNum).toFixed(1);
      displayLabel = pawnsNum > 0 ? `+${pawns}` : (pawnsNum < 0 ? `-${pawns}` : '0.0');
      isWhiteAdvantage = whiteCp >= 0;
    } else if (whiteCp !== undefined && whiteCp !== null) {
      try {
        const sigmoid = 100.0 / (1.0 + Math.exp(-0.00368208 * whiteCp));
        whitePercent = Math.max(3.0, Math.min(97.0, sigmoid));
      } catch {
        whitePercent = whiteCp >= 0 ? 97.0 : 3.0;
      }
      const pawnsNum = Math.abs(whiteCp) < 5 ? 0 : whiteCp / 100.0;
      const pawns = Math.abs(pawnsNum).toFixed(1);
      displayLabel = pawnsNum > 0 ? `+${pawns}` : (pawnsNum < 0 ? `-${pawns}` : '0.0');
      isWhiteAdvantage = whiteCp >= 0;
    }

    lastEvalRef.current = {
      percent: whitePercent,
      label: displayLabel,
      isWhiteAdvantage,
      hasValidData: true
    };
  } else if (lastEvalRef.current.hasValidData) {
    whitePercent = lastEvalRef.current.percent;
    displayLabel = lastEvalRef.current.label;
    isWhiteAdvantage = lastEvalRef.current.isWhiteAdvantage;
  }

  const whiteHeight = flipped ? 100.0 - whitePercent : whitePercent;

  // Badge position: sits inside the dominating player's color block
  const badgeInWhite = flipped ? !isWhiteAdvantage : isWhiteAdvantage;

  return (
    <div
      data-testid="evaluation-bar"
      style={{ height: typeof height === 'number' ? `${height}px` : height }}
      className="relative flex flex-col items-center w-8 bg-[#21201d] rounded-xl overflow-hidden shadow-2xl border-2 border-[#3d3a34] select-none shrink-0"
    >
      {/* Top Black portion */}
      <div className="flex-1 w-full bg-[#272522]" />

      {/* Center 50% Equality Notch */}
      <div className="absolute top-1/2 left-0 right-0 h-[1px] bg-white/20 z-10 pointer-events-none" />

      {/* Bottom White portion with fluid spring-like cubic-bezier transition */}
      <div
        className="w-full bg-[#f1f1f1]"
        style={{
          height: `${whiteHeight}%`,
          transition: 'height 300ms cubic-bezier(0.4, 0, 0.2, 1)'
        }}
      />

      {/* Score Label Badge */}
      <div
        className={`absolute left-0 right-0 py-1 text-[11px] font-black text-center tracking-tight pointer-events-none transition-all duration-300 z-20 ${
          badgeInWhite
            ? 'bottom-2.5 text-[#21201d]'
            : 'top-2.5 text-[#f1f1f1]'
        }`}
      >
        {displayLabel}
      </div>
    </div>
  );
}
