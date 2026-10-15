import { useEffect, useRef } from 'react';
import { BookOpen, Star, RotateCcw, Eye } from 'lucide-react';
import { explanationForSide, explanationInWords, moveInWords } from '../utils/explanationText';

const descriptions = {
  brilliant: ['brilliant', '!!', '#1baca6'], great: ['a great move', '!', '#5c8bb0'],
  best: ['the best move', '★', '#81b64c'], excellent: ['excellent', '✓', '#96bc4b'],
  good: ['a good move', '✓', '#96bc4b'], book: ['a book move', '', '#d5a47e'],
  forced: ['forced', '→', '#9ca3af'], inaccuracy: ['an inaccuracy', '?!', '#f0c15c'],
  mistake: ['a mistake', '?', '#e58f2a'], miss: ['a missed opportunity', '✕', '#ee6655'],
  blunder: ['a blunder', '??', '#ca3431'],
  pending: ['being analysed', '⏳', '#9ca3af'], unavailable: ['not analysed', '!', '#9ca3af'],
};

function evaluationLabel(evaluation = {}) {
  if (!evaluation) return null;
  if (evaluation.white_mate === 0) return evaluation.white_cp < 0 ? '-M0' : 'M0';
  if (evaluation.white_mate != null) return `${evaluation.white_mate < 0 ? '-' : ''}M${Math.abs(evaluation.white_mate)}`;
  if (evaluation.white_cp == null) return null;
  const score = evaluation.white_cp / 100;
  return `${score > 0 ? '+' : ''}${score.toFixed(2)}`;
}

export default function MobileCoach({ currentPosition, completeExplanation, usePieceNames, page, onPageChange, hasBestAlternative,
  isRetryMode, retryFeedback, onStartRetry, onCancelRetry, onShowSolution }) {
  const track = useRef(null);
  useEffect(() => {
    track.current?.scrollTo({ left: 0, behavior: 'instant' });
    track.current?.querySelectorAll('article').forEach(slide => { slide.scrollTop = 0; });
    onPageChange(0);
  }, [currentPosition?.fen_before, currentPosition?.san, hasBestAlternative, isRetryMode, onPageChange]);
  useEffect(() => {
    if (track.current && Math.abs(track.current.scrollLeft - page * track.current.clientWidth) > 2) {
      track.current.scrollTo({ left: page * track.current.clientWidth, behavior: 'instant' });
    }
  }, [page]);

  const { san, color, classification = {}, explanation = {}, best_move, eval: evaluation } = currentPosition || {};
  const type = classification.classification || 'good';
  const isIllustration = ['Illustration', 'Engine line'].includes(classification.name);
  const [description, symbol, accent] = isIllustration ? ['', '•', '#5c8bb0'] : descriptions[type] || descriptions.good;
  const moveName = move => usePieceNames ? moveInWords(move) : move;
  const readable = text => explanationForSide(explanationInWords(text, usePieceNames), color);
  const played = readable((completeExplanation && explanation.complete_why_played) || explanation.why_played || 'Play or select a move to get coaching.');
  const best = readable((completeExplanation && explanation.complete_why_best) || explanation.why_best || played);
  const mateAlreadyExists = explanation.teaching?.evidence?.some(fact => fact.startsWith('Stockfish already finds forced mate against you before this move'));
  const title = san ? `${moveName(san)} · ${classification.name || description}` : 'Your move coach';
  const score = evaluationLabel(evaluation);
  const needsPractice = ['inaccuracy', 'mistake', 'miss', 'blunder'].includes(type);

  return <section className={`mobile-coach${explanation.ai_coach_commentary ? ' mobile-coach-has-ai' : ''}`} data-testid="coach-panel" data-ply={currentPosition?.ply} aria-label={color ? `${color === 'white' ? 'White' : 'Black'}'s move coach` : 'Move coach'} style={{ '--coach-accent': accent }}>
    <img src="/coach/tutor.webp" alt="" width="72" height="80" className="mobile-coach-portrait" />
    <div className="mobile-coach-paper">
      {isRetryMode ? <div className="mobile-coach-practice" role="region" aria-label="Move practice">
        <strong>Find the better move</strong>
        <p role="status">{retryFeedback ? readable(retryFeedback.message) : 'Try it on the board.'}</p>
        <div className="mobile-coach-links"><button onClick={onShowSolution}><Eye size={14} /> Show solution</button><button onClick={onCancelRetry}>Exit practice</button></div>
      </div> : <>
        <div ref={track} className={`mobile-coach-track${hasBestAlternative ? '' : ' mobile-coach-track-single'}`} data-testid="coach-swipe-track" data-page-count={hasBestAlternative ? 2 : 1} role="region" aria-label={hasBestAlternative ? 'Swipe between the played move and engine recommendation' : 'Played move explanation'}
          onScroll={event => {
            const nextPage = Math.round(event.currentTarget.scrollLeft / event.currentTarget.clientWidth);
            if (Math.abs(event.currentTarget.scrollLeft - nextPage * event.currentTarget.clientWidth) < 2 && nextPage !== page) onPageChange(nextPage);
          }}>
          <article className="mobile-coach-slide" data-testid="played-summary" aria-label="Played move">
            <div className="mobile-coach-title"><span className="mobile-move-badge" style={{ background: accent }}>{type === 'book' && !isIllustration ? <BookOpen size={13} /> : symbol}</span><strong>{title}</strong>{score && <span className="mobile-eval-score" title="Evaluation from White's perspective">{score}</span>}</div>
            <p>{played}</p>
            {explanation.ai_coach_commentary && <small data-testid="ai-coach-commentary"><strong>Optional AI comment</strong><br />{readable(explanation.ai_coach_commentary)}</small>}
            {mateAlreadyExists && <small data-testid="position-context">Forced mate already existed; this rating compares remaining options.</small>}
            {isIllustration && <small>Legal illustration; replies may vary.</small>}
          </article>
          {hasBestAlternative && <article className="mobile-coach-slide" data-testid="best-summary" aria-label="Engine recommendation">
            <div className="mobile-coach-title"><span className="mobile-move-badge" style={{ background: '#81b64c' }}><Star size={13} fill="currentColor" /></span><strong>{best_move?.san ? `Best: ${moveName(best_move.san)}` : 'Engine recommendation'}</strong>
              {needsPractice && <button className="mobile-coach-try" onClick={onStartRetry} aria-label="Try the better move" title="Try the better move"><RotateCcw size={13} /> Try</button>}
            </div>
            <p>{best}</p>
          </article>}
        </div>
        {hasBestAlternative && <div className="mobile-coach-pagination" aria-label="Explanation pages">
          <button aria-label="Show played move explanation" aria-pressed={page === 0} onClick={() => onPageChange(0)} />
          <button aria-label="Show best move explanation" aria-pressed={page === 1} onClick={() => onPageChange(1)} />
          <span title={page === 0 ? undefined : `From the position before ${san}`}>{page === 0 ? 'Swipe for the best move' : `Instead of ${moveName(san)}`}</span>
        </div>}
      </>}
    </div>
  </section>;
}
