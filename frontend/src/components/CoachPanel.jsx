import React, { useState } from 'react';
import { 
  Sparkles, Star, ChevronLeft, ChevronRight, RotateCcw, 
  Eye, Play, ChevronDown, ChevronUp, Layers, Compass, ArrowRight, CheckCircle2, ThumbsUp
} from 'lucide-react';

const BADGE_CONFIG = {
  brilliant: { label: 'Brilliant', symbol: '!!', color: '#1baca6', emotion: '🏆', mood: 'Spectacular sacrifice!' },
  great: { label: 'Great Move', symbol: '!', color: '#5c8bb0', emotion: '🔥', mood: 'Only winning move!' },
  best: { label: 'Best Move', symbol: '★', color: '#81b64c', emotion: '⭐', mood: 'Top engine choice' },
  excellent: { label: 'Excellent', symbol: '👍', color: '#96bc4b', emotion: '👍', mood: 'Outstanding move!' },
  book: { label: 'Book Move', symbol: '📖', color: '#d5a47e', emotion: '📚', mood: 'Opening theory' },
  forced: { label: 'Forced', symbol: '➔', color: '#6b7280', emotion: '🔒', mood: 'Only legal move' },
  good: { label: 'Good', symbol: '✓', color: '#96bc4b', emotion: '👍', mood: 'Solid move' },
  inaccuracy: { label: 'Inaccuracy', symbol: '?!', color: '#f0c15c', emotion: '🤔', mood: 'Conceded initiative' },
  mistake: { label: 'Mistake', symbol: '?', color: '#e58f2a', emotion: '😬', mood: 'Tactical misstep' },
  miss: { label: 'Miss', symbol: '✕', color: '#ee6655', emotion: '🤦‍♂️', mood: 'Missed winning chance' },
  blunder: { label: 'Blunder', symbol: '??', color: '#ca3431', emotion: '😱', mood: 'Severe oversight' },
};

export default function CoachPanel({
  currentPosition,
  showBestMoveArrow,
  setShowBestMoveArrow,
  showPlayedMoveArrow,
  setShowPlayedMoveArrow,
  onPreviewLine,
  isRetryMode,
  onStartRetry,
  onCancelRetry,
  retryFeedback,
  onShowSolution,
  onPrevKeyMoment,
  onNextKeyMoment
}) {
  const [detailFilter, setDetailFilter] = useState('all'); // 'all' | 'played' | 'best' | 'line'
  const [expandedBoards, setExpandedBoards] = useState({ played: true, best: true, line: true });

  const toggleBoard = (key) => {
    setExpandedBoards(prev => ({ ...prev, [key]: !prev[key] }));
  };

  if (!currentPosition) {
    return (
      <div className="flex flex-col items-center justify-center p-6 bg-[#262421] rounded-2xl border border-[#3d3a34] text-gray-400 text-center h-[420px] select-none">
        <div className="text-4xl mb-3">♟️</div>
        <h3 className="text-sm font-black text-gray-200 uppercase tracking-wider">ChessTutor Game Review</h3>
        <p className="text-xs mt-1 text-gray-400">Load a game to receive move-by-move Grandmaster coaching.</p>
      </div>
    );
  }

  const { san, color, move_number, classification, explanation, best_move } = currentPosition;
  const cType = classification?.classification || 'good';
  const badge = BADGE_CONFIG[cType] || BADGE_CONFIG.good;

  const isMistakeOrBlunder = ['blunder', 'mistake', 'miss', 'inaccuracy'].includes(cType);
  const bestSan = best_move?.san || '';
  const refutationSan = explanation?.refutation_san || [];
  const isWhite = color === 'white';

  return (
    <div data-testid="coach-panel" className="flex flex-col bg-[#262421] rounded-2xl border border-[#3d3a34] overflow-hidden shadow-2xl text-gray-100 h-[430px] max-h-[430px] min-h-[430px] transition-all">
      {/* 1. FIXED TOP REVIEW BANNER (Height: 110px) */}
      <div
        className="px-4 py-2.5 border-b border-[#383530] bg-[#1e1d1a] shrink-0"
        style={{ borderTop: `4px solid ${badge.color}` }}
      >
        <div className="flex items-center justify-between">
          {/* Avatar + Move Info */}
          <div className="flex items-center gap-3">
            <div className="relative flex items-center justify-center w-10 h-10 rounded-xl bg-[#262421] border border-[#3d3a34] text-xl shadow-inner select-none shrink-0">
              {badge.emotion}
              <div
                className="absolute -bottom-1 -right-1 flex items-center justify-center w-4 h-4 rounded-full text-[9px] font-black text-white shadow-md"
                style={{ backgroundColor: badge.color }}
              >
                {cType === 'excellent' || badge.symbol === '👍' ? (
                  <ThumbsUp className="w-2.5 h-2.5 text-white fill-white" />
                ) : (
                  badge.symbol
                )}
              </div>
            </div>

            <div>
              <div className="flex items-center gap-2">
                <span className="text-[10px] uppercase font-bold px-1.5 py-0.5 rounded bg-black/40 text-gray-300">
                  {move_number}. {isWhite ? 'White' : 'Black'}
                </span>
                <span className="text-sm font-black text-white font-mono">{san}</span>
              </div>
              <h2 className="text-base font-black tracking-tight" style={{ color: badge.color }}>
                {badge.label}
              </h2>
            </div>
          </div>

          {/* Key Moments Nav Controls */}
          <div className="flex items-center gap-1 bg-[#191816] p-1 rounded-xl border border-[#33312c]">
            <button
              onClick={onPrevKeyMoment}
              className="p-1 rounded-lg hover:bg-[#33312c] text-gray-300 transition-colors"
              title="Previous Key Moment"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <span className="text-[10px] font-bold text-gray-400 px-1 select-none">Moments</span>
            <button
              onClick={onNextKeyMoment}
              className="p-1 rounded-lg hover:bg-[#33312c] text-gray-300 transition-colors"
              title="Next Key Moment"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Fixed 2-Line Headline Container (Zero Layout Shift) */}
        <div className="mt-2 h-[34px] flex items-center">
          <p className="text-xs font-semibold text-gray-200 line-clamp-2 leading-tight" title={explanation?.headline}>
            {explanation?.headline || badge.mood}
          </p>
        </div>
      </div>

      {/* 2. CONCISE FILTER BAR / BOARD SELECTOR (Height: 36px) */}
      <div className="flex flex-wrap items-center justify-between gap-1 px-3 py-1 bg-[#1a1916] border-b border-[#302e29] text-[11px] font-semibold shrink-0">
        <div className="flex flex-wrap items-center gap-1">
          <button
            onClick={() => setDetailFilter('all')}
            className={`px-2 py-0.5 rounded-md transition-colors ${
              detailFilter === 'all' ? 'bg-[#81b64c] text-black font-bold' : 'text-gray-400 hover:text-white'
            }`}
          >
            All Boards
          </button>
          <button
            onClick={() => setDetailFilter('played')}
            className={`px-2 py-0.5 rounded-md transition-colors ${
              detailFilter === 'played' ? 'bg-[#3b3834] text-white font-bold' : 'text-gray-400 hover:text-white'
            }`}
          >
            Move Played
          </button>
          <button
            onClick={() => setDetailFilter('best')}
            className={`px-2 py-0.5 rounded-md transition-colors ${
              detailFilter === 'best' ? 'bg-[#3b3834] text-white font-bold' : 'text-gray-400 hover:text-white'
            }`}
          >
            Engine Best
          </button>
          {refutationSan.length > 0 && (
            <button
              onClick={() => setDetailFilter('line')}
              className={`px-2 py-0.5 rounded-md transition-colors ${
                detailFilter === 'line' ? 'bg-[#3b3834] text-white font-bold' : 'text-gray-400 hover:text-white'
              }`}
            >
              Continuation
            </button>
          )}
          {explanation?.proverb && (
            <button
              onClick={() => setDetailFilter('rule')}
              className={`px-2 py-0.5 rounded-md transition-colors ${
                detailFilter === 'rule' ? 'bg-[#3b3834] text-white font-bold' : 'text-gray-400 hover:text-white'
              }`}
            >
              GM Rule
            </button>
          )}
        </div>

        <div className="text-[10px] text-gray-500 font-mono">
          {detailFilter.toUpperCase()}
        </div>
      </div>

      {/* 3. SCROLLABLE RESIZABLE DETAIL BOARDS (Flexible height inside fixed container) */}
      <div className="flex-1 overflow-y-auto p-3 space-y-2.5">
        {/* RETRY PRACTICE ACTIVE MODE */}
        {isRetryMode ? (
          <div className="h-full flex flex-col justify-center items-center text-center p-4 bg-[#1e1d1a] rounded-xl border border-[#33312c] space-y-3">
            <div className="w-10 h-10 rounded-full bg-yellow-500/20 text-yellow-400 flex items-center justify-center text-lg font-bold">
              <RotateCcw className="w-5 h-5 animate-spin-reverse" />
            </div>
            <div>
              <h4 className="text-xs font-bold text-yellow-400 uppercase tracking-wider">Practice Mode Active</h4>
              <p className="text-xs text-gray-300 mt-1">
                Drag a piece on the board to play the best continuation!
              </p>
            </div>
            {retryFeedback && (
              <div className={`text-xs font-bold p-2 rounded-lg w-full ${
                retryFeedback.is_best ? 'bg-green-900/40 text-green-300 border border-green-700/50' : 'bg-orange-900/40 text-orange-300 border border-orange-700/50'
              }`}>
                {retryFeedback.message}
              </div>
            )}
          </div>
        ) : (
          <>
            {/* BOARD 1: THE MOVE YOU PLAYED */}
            {(detailFilter === 'all' || detailFilter === 'played') && (
              <div className="bg-[#1f1e1b] rounded-xl border border-[#33312c] overflow-hidden transition-all shadow-sm">
                <button
                  onClick={() => toggleBoard('played')}
                  className="w-full flex items-center justify-between px-3 py-2 bg-[#1b1a18] hover:bg-[#23211e] text-left transition-colors"
                >
                  <div className="flex items-center gap-2">
                    <span className="w-2 h-2 rounded-full" style={{ backgroundColor: badge.color }} />
                    <span className="text-[11px] font-bold text-gray-300 uppercase tracking-wider">
                      Move Played: {san}
                    </span>
                  </div>
                  {expandedBoards.played ? (
                    <ChevronUp className="w-3.5 h-3.5 text-gray-400" />
                  ) : (
                    <ChevronDown className="w-3.5 h-3.5 text-gray-400" />
                  )}
                </button>
                {expandedBoards.played && (
                  <div className="p-3 text-xs text-gray-300 font-medium leading-relaxed border-t border-[#2a2926]">
                    {explanation?.played_facts?.length ? <div className="space-y-2.5">
                      {explanation.played_facts.map((fact, index) => <p key={index}>{fact.text}</p>)}
                      {explanation.refutation_steps?.[0] && <p className="border-t border-[#383530] pt-2 text-cyan-200">
                        Engine reply: <span className="font-mono font-bold">{explanation.refutation_steps[0].move}</span> — {explanation.refutation_steps[0].text}
                      </p>}
                    </div> : explanation?.why_played || `Played ${san}.`}
                  </div>
                )}
              </div>
            )}

            {/* BOARD 2: ENGINE BEST MOVE */}
            {(detailFilter === 'all' || detailFilter === 'best') && (
              <div className="bg-[#1f1e1b] rounded-xl border border-[#33312c] overflow-hidden transition-all shadow-sm">
                <button
                  onClick={() => toggleBoard('best')}
                  className="w-full flex items-center justify-between px-3 py-2 bg-[#1b1a18] hover:bg-[#23211e] text-left transition-colors"
                >
                  <div className="flex items-center gap-2">
                    <Star className="w-3.5 h-3.5 fill-[#81b64c] text-[#81b64c]" />
                    <span className="text-[11px] font-bold text-[#81b64c] uppercase tracking-wider">
                      Engine Move: {bestSan || san}
                    </span>
                  </div>
                  {expandedBoards.best ? (
                    <ChevronUp className="w-3.5 h-3.5 text-gray-400" />
                  ) : (
                    <ChevronDown className="w-3.5 h-3.5 text-gray-400" />
                  )}
                </button>
                {expandedBoards.best && (
                  <div className="p-3 text-xs text-gray-300 font-medium leading-relaxed border-t border-[#2a2926]">
                    {explanation?.best_facts?.length ? <div className="space-y-2.5">
                      {explanation.best_facts.map((fact, index) => <p key={index}>{fact.text}</p>)}
                    </div> : <p>{explanation?.why_best || `Recommended move was ${bestSan}.`}</p>}
                    {explanation?.best_steps?.length > 0 && <div className="mt-3 space-y-2 border-t border-[#383530] pt-3">
                      <p className="text-[10px] font-bold uppercase tracking-wide text-[#a9d777]">Why the engine line works · example continuation</p>
                      {explanation.best_steps.slice(1).map(step => <p key={step.move}><span className="font-mono font-bold text-[#c1dfa4]">{step.move}</span> — {step.text}</p>)}
                    </div>}
                  </div>
                )}
              </div>
            )}

            {/* BOARD 3: CONTINUATION / REFUTATION */}
            {refutationSan.length > 0 && (detailFilter === 'all' || detailFilter === 'line') && (
              <div className="bg-[#1a1916] rounded-xl border border-[#33312c] overflow-hidden transition-all shadow-sm">
                <button
                  onClick={() => toggleBoard('line')}
                  className="w-full flex items-center justify-between px-3 py-2 bg-[#151412] hover:bg-[#1f1e1b] text-left transition-colors"
                >
                  <div className="flex items-center gap-2">
                    <Layers className="w-3.5 h-3.5 text-cyan-400" />
                    <span className="text-[11px] font-bold text-cyan-400 uppercase tracking-wider">
                      Continuation Line ({refutationSan.length} moves)
                    </span>
                  </div>
                  {expandedBoards.line ? (
                    <ChevronUp className="w-3.5 h-3.5 text-gray-400" />
                  ) : (
                    <ChevronDown className="w-3.5 h-3.5 text-gray-400" />
                  )}
                </button>
                {expandedBoards.line && (
                  <div className="border-t border-[#262522]">
                  <div className="p-2.5 flex items-center justify-between gap-2">
                    <div className="font-mono text-xs text-green-400 bg-black/60 px-2 py-1 rounded truncate flex-1">
                      {refutationSan.join(' ')}
                    </div>
                    <button
                      onClick={() => onPreviewLine && onPreviewLine(refutationSan)}
                      className="px-2.5 py-1 text-[11px] font-bold bg-[#33312c] hover:bg-[#3d3a34] text-gray-200 rounded-lg shrink-0 transition-colors"
                    >
                      Preview Line
                    </button>
                  </div>
                    {explanation?.refutation_steps?.length > 0 && <div className="space-y-2 px-3 pb-3 text-xs leading-relaxed text-gray-300">
                      <p className="text-[10px] font-bold text-cyan-300">Engine continuation; replies are not necessarily forced.</p>
                      {explanation.refutation_steps.map(step => <p key={step.move}><span className="font-mono font-bold text-cyan-300">{step.move}</span> — {step.text}</p>)}
                    </div>}
                  </div>
                )}
              </div>
            )}

            {/* BOARD 4: CONTEXTUAL GRANDMASTER RULE */}
            {explanation?.proverb && (detailFilter === 'all' || detailFilter === 'rule') && (
              <div className={`rounded-xl border overflow-hidden transition-all shadow-sm ${
                isMistakeOrBlunder
                  ? 'bg-[#241a14] border-[#5e3818]'
                  : 'bg-[#14231b] border-[#1d4d33]'
              }`}>
                <button
                  onClick={() => toggleBoard('rule')}
                  className={`w-full flex items-center justify-between px-3 py-2 text-left transition-colors ${
                    isMistakeOrBlunder
                      ? 'bg-[#1e140d] hover:bg-[#281b12] border-b border-[#4d2c12]'
                      : 'bg-[#0f1d16] hover:bg-[#172b20] border-b border-[#183d28]'
                  }`}
                >
                  <div className="flex items-center gap-2">
                    {isMistakeOrBlunder ? (
                      <Compass className="w-3.5 h-3.5 text-amber-400" />
                    ) : (
                      <Sparkles className="w-3.5 h-3.5 text-emerald-400" />
                    )}
                    <span className={`text-[11px] font-black uppercase tracking-wider ${
                      isMistakeOrBlunder ? 'text-amber-400' : 'text-emerald-400'
                    }`}>
                      {explanation?.proverb_title || (isMistakeOrBlunder ? 'Grandmaster Rule to Remember' : 'Grandmaster Principle Executed')}
                    </span>
                  </div>
                  {expandedBoards.rule !== false ? (
                    <ChevronUp className="w-3.5 h-3.5 text-gray-400" />
                  ) : (
                    <ChevronDown className="w-3.5 h-3.5 text-gray-400" />
                  )}
                </button>
                {expandedBoards.rule !== false && (
                  <div className={`p-3 text-xs font-medium leading-relaxed ${
                    isMistakeOrBlunder ? 'text-amber-200/90' : 'text-emerald-200/90'
                  }`}>
                    {explanation.proverb}
                  </div>
                )}
              </div>
            )}
          </>
        )}
      </div>

      {/* 4. FIXED ACTION BAR AT BOTTOM (Height: 48px, Zero Layout Shift) */}
      <div className="h-[48px] px-3 bg-[#1e1d1a] border-t border-[#33312c] flex items-center justify-between shrink-0">
        {isRetryMode ? (
          <>
            <button
              onClick={onShowSolution}
              className="flex items-center gap-1.5 px-3 py-1.5 bg-[#33312c] hover:bg-[#3d3a34] text-gray-200 text-xs font-bold rounded-lg transition-colors"
            >
              <Eye className="w-3.5 h-3.5" />
              Show Solution
            </button>
            <button
              onClick={onCancelRetry}
              className="text-xs text-gray-400 hover:text-white underline font-semibold"
            >
              Exit Practice
            </button>
          </>
        ) : isMistakeOrBlunder ? (
          <button
            onClick={onStartRetry}
            className="w-full py-2 bg-[#81b64c] hover:bg-[#72a142] text-black font-black text-xs uppercase tracking-wider rounded-xl transition-all shadow-md flex items-center justify-center gap-2 active:scale-98"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            Retry This Move (Practice)
          </button>
        ) : (
          <div className="w-full flex items-center justify-between text-xs text-gray-400 px-1 font-semibold">
            <div className="flex items-center gap-1.5 text-[#81b64c]">
              <CheckCircle2 className="w-4 h-4" />
              <span className="text-[11px] font-bold uppercase tracking-wider">Engine Approved</span>
            </div>
            <span className="text-[11px] text-gray-500 font-mono">
              Eval: {currentPosition?.eval?.cp !== undefined ? `${(currentPosition.eval.cp / 100).toFixed(1)} pawns` : '0.0'}
            </span>
          </div>
        )}
      </div>
    </div>
  );
}
