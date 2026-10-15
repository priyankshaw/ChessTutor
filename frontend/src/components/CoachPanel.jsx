import React, { useEffect, useRef } from 'react';
import { ChevronLeft, ChevronRight, RotateCcw, Eye, Star } from 'lucide-react';
import { explanationForSide, explanationInWords, moveInWords } from '../utils/explanationText';

const BADGES = {
  brilliant: ['Brilliant', '!!', '#1baca6'], great: ['Great move', '!', '#5c8bb0'],
  best: ['Best move', '★', '#81b64c'], excellent: ['Excellent', '✓', '#96bc4b'],
  book: ['Book move', '📖', '#d5a47e'], forced: ['Forced', '➔', '#9ca3af'],
  good: ['Good move', '✓', '#96bc4b'], inaccuracy: ['Inaccuracy', '?!', '#f0c15c'],
  mistake: ['Mistake', '?', '#e58f2a'], miss: ['Miss', '✕', '#ee6655'], blunder: ['Blunder', '??', '#ca3431'],
  pending: ['Evaluating...', '⏳', '#9ca3af'], unavailable: ['Analysis unavailable', '!', '#9ca3af'],
};

export default function CoachPanel({ currentPosition, nextPlayedPosition, completeExplanation = false, usePieceNames = false, onPreviewLine, isRetryMode, onStartRetry,
  onCancelRetry, retryFeedback, onShowSolution, onPrevKeyMoment, onNextKeyMoment }) {
  const bodyRef = useRef(null);
  useEffect(() => {
    if (bodyRef.current) bodyRef.current.scrollTop = 0;
  }, [currentPosition?.fen_before, currentPosition?.san, isRetryMode, completeExplanation, usePieceNames]);
  if (!currentPosition) return <section data-testid="coach-panel" className="coach-card p-6 text-center text-gray-400">
    <h3 className="font-bold text-gray-200">Move coach</h3>
    <p className="mt-2 text-sm">Select a move to see its main effect.</p>
  </section>;

  const { san, color, move_number, classification, explanation = {}, best_move } = currentPosition;
  const type = classification?.classification || 'good';
  const [label, symbol, badgeColor] = ['Engine line', 'Illustration'].includes(classification?.name) ? [classification.name, '•', '#5c8bb0'] : BADGES[type] || BADGES.good;
  const bestSan = best_move?.san;
  const different = bestSan && bestSan !== san;
  const needsPractice = ['inaccuracy', 'mistake', 'miss', 'blunder'].includes(type);
  const steps = explanation.best_steps || [];
  const replySteps = explanation.refutation_steps || [];
  const teaching = explanation.teaching || {};
  const wasAlreadyLost = teaching.evidence?.some(fact => fact.startsWith('Stockfish already finds forced mate against you before this move'));
  const side = color === 'white' ? 'White' : 'Black';
  const opponent = color === 'white' ? 'Black' : 'White';
  const readable = text => explanationForSide(explanationInWords(text, usePieceNames), color);
  const moveName = move => usePieceNames ? moveInWords(move) : move;

  return <section data-testid="coach-panel" data-ply={currentPosition.ply} className="coach-card" style={{ '--coach-accent': badgeColor }}>
    <header className="coach-heading">
      <div className="min-w-0">
        <span className="text-xs text-gray-400">{move_number}{color === 'white' ? '.' : '...'} {color === 'white' ? 'White' : 'Black'}</span>
        <div className="flex items-center gap-2 mt-1">
          <span className="text-xl font-bold font-mono">{san}</span>
          <span className="coach-badge">{symbol} {label}</span>
        </div>
      </div>
      <div className="flex items-center gap-1 shrink-0">
        <button aria-label="Previous key moment" title="Previous Key Moment" onClick={onPrevKeyMoment} className="coach-icon"><ChevronLeft size={17} /></button>
        <button aria-label="Next key moment" title="Next Key Moment" onClick={onNextKeyMoment} className="coach-icon"><ChevronRight size={17} /></button>
      </div>
    </header>
    {isRetryMode ? <div ref={bodyRef} className="coach-body" tabIndex={0} role="region" aria-label="Move practice">
      <p className="text-sm text-[#c1dfa4]">Find the better move on the board.</p>
      {retryFeedback && <p role="status" className="text-sm">{readable(retryFeedback.message)}</p>}
      <div className="flex flex-wrap gap-3">
        <button className="coach-link" onClick={onShowSolution}><Eye size={15} /> Show solution</button>
        <button className="coach-link" onClick={onCancelRetry}>Exit practice</button>
      </div>
    </div> : <div ref={bodyRef} className="coach-body" tabIndex={0} role="region" aria-label="Move explanation">
      {classification?.name === 'Illustration' && <p className="text-xs leading-relaxed text-gray-400">Legal illustration; replies may vary.</p>}
      {wasAlreadyLost && <p data-testid="position-context" className="text-xs leading-relaxed text-gray-400">Forced mate already existed against {color === 'white' ? 'White' : 'Black'}; this rating compares remaining options.</p>}
      <div className="coach-takeaway" data-testid="played-summary">
        <span className="coach-caption">{side}'s move{teaching.theme && <span className="text-gray-500">· {teaching.theme}</span>}</span>
        <p>{readable((completeExplanation && explanation.complete_why_played) || explanation.why_played || 'Engine analysis in progress…')}</p>
      </div>
      {explanation.ai_coach_commentary && <div className="coach-takeaway" data-testid="ai-coach-commentary">
        <span className="coach-caption">Optional AI comment</span><p>{readable(explanation.ai_coach_commentary)}</p>
      </div>}
      {different && <div className="coach-takeaway coach-recommendation" data-testid="best-summary">
        <span className="coach-caption"><Star size={13} /> Better for {side}: <strong>{moveName(bestSan)}</strong></span>
        <span className="block text-[10px] text-gray-500 mt-1">From the position before {move_number}{color === 'white' ? '.' : '…'}{san}.</span>
        <p>{readable((completeExplanation && explanation.complete_why_best) || explanation.why_best || 'Calculating the better continuation…')}</p>
      </div>}
      {!!steps.length && <details key={`${currentPosition.fen_before}-${san}`} className="coach-details">
        <summary>Show why &amp; compare lines</summary>
        <div className="pt-3 space-y-3">
          {teaching.lesson && <p className="text-xs leading-relaxed text-[#c1dfa4]" data-testid="coaching-lesson">{explanationInWords(teaching.lesson, usePieceNames)}</p>}
          <p className="text-[11px] text-gray-500">Analysis example · possible replies</p>
          <div className="flex flex-wrap gap-1.5">
            {steps.map((step, index) => <span key={step.move} className="coach-line-move" title={explanationForSide(explanationInWords((completeExplanation && step.complete_text) || step.text, usePieceNames), index % 2 ? (color === 'white' ? 'black' : 'white') : color)}>{usePieceNames ? moveName(step.san) : step.move}</span>)}
          </div>
          <button className="coach-link" onClick={() => onPreviewLine?.(steps.map(step => step.san), 'best')}>Explore this line <ChevronRight size={14} /></button>
          {different && !!replySteps.length && <div className="border-t border-[#383530] pt-3">
            {nextPlayedPosition && <p className="text-xs text-gray-400 mb-2" data-testid="recorded-reply">In the game, {opponent} played {moveName(nextPlayedPosition.san)}.</p>}
            <p className="coach-caption mb-2" data-testid="suggested-reply">Possible {opponent} reply after {moveName(san)}</p>
            <div className="flex flex-wrap gap-1.5 mb-3">{[san, ...replySteps.map(step => step.san)].slice(0, 5).map((move, index) => <span className="coach-line-move" key={index}>{moveName(move)}</span>)}</div>
            <button className="coach-link" onClick={() => onPreviewLine?.(teaching.played_line || [san, ...replySteps.map(step => step.san)], 'played')}>Compare your line <ChevronRight size={14} /></button>
          </div>}
          {teaching.evidence?.length > 0 && <ul className="space-y-2 text-xs text-gray-400 leading-relaxed">{teaching.evidence.map((evidence, index) => <li key={index}>{readable(evidence)}</li>)}</ul>}
          {teaching.comparison_line?.length > 0 && <button className="coach-link" onClick={() => onPreviewLine?.(teaching.comparison_line, 'proof')}>{teaching.comparison_label || 'Test the countercapture'} <ChevronRight size={14} /></button>}
          {completeExplanation && explanation.complete_evidence?.map((idea, index) => <div className="space-y-2" key={index}>
            <p className="text-xs leading-relaxed text-gray-400">{readable(idea.text)}</p>
            <button className="coach-link" onClick={() => onPreviewLine?.(idea.line, 'purpose')}>Test {readable(idea.label)} <ChevronRight size={14} /></button>
          </div>)}
          {explanation.played_facts?.find(fact => fact.kind === 'shield') && <p className="text-xs text-gray-400 leading-relaxed">
            {readable(explanation.played_facts.find(fact => fact.kind === 'shield').text)}
          </p>}
        </div>
      </details>}
      {needsPractice && <button className="coach-practice" onClick={onStartRetry}><RotateCcw size={15} /> Try the better move</button>}
    </div>}
  </section>;
}
