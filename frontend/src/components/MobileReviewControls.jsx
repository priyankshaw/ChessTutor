import { useEffect, useRef } from 'react';
import { ChevronLeft, ChevronRight, Eye, Star, Award } from 'lucide-react';

export default function MobileReviewControls({ positions, currentIndex, onSelectIndex, onPrev, onNext,
  onSummary, onBest, hasBestAlternative, onToggleArrows, showArrows, isVariationActive }) {
  const list = useRef(null);
  const active = useRef(null);
  useEffect(() => {
    if (!active.current || !list.current) return;
    const row = active.current.getBoundingClientRect();
    const viewport = list.current.getBoundingClientRect();
    list.current.scrollTo({ left: list.current.scrollLeft + row.left - viewport.left - (viewport.width - row.width) / 2, behavior: 'instant' });
  }, [currentIndex]);

  return <footer className="mobile-review-controls" data-testid="mobile-review-controls">
    <div className="mobile-move-strip" data-testid="move-list">
      <button aria-label="Previous move" title="Previous Move (Left Arrow)" onClick={onPrev} disabled={!isVariationActive && currentIndex < 0}><ChevronLeft size={23} /></button>
      <div ref={list} className="mobile-move-track" aria-label="Game moves">
        {positions.map((position, index) => <button key={`${position.ply}-${index}`} ref={currentIndex === index ? active : null}
          aria-current={currentIndex === index ? 'step' : undefined} aria-label={`${position.move_number}${position.color === 'white' ? '.' : '...'} ${position.san}`}
          onClick={() => onSelectIndex(index)} data-index={index}>
          <span>{position.color === 'white' || index === 0 ? `${position.move_number}${position.color === 'white' ? '.' : '…'}` : ''}</span><strong>{position.san}</strong>
        </button>)}
      </div>
      <button aria-label="Next move" aria-keyshortcuts="ArrowRight Space" title="Next Move (Right Arrow)" onClick={onNext} disabled={!isVariationActive && currentIndex >= positions.length - 1}><ChevronRight size={23} /></button>
    </div>
    <nav className="mobile-review-toolbar" aria-label="Review controls" data-testid="move-controls">
      <div className="mobile-review-actions" data-has-best={hasBestAlternative}>
        <button aria-label="Show move arrows" aria-pressed={showArrows} onClick={onToggleArrows}><Eye size={20} /><span>Show</span></button>
        {hasBestAlternative && <button aria-label="Show best move" onClick={onBest}><Star size={20} /><span>Best</span></button>}
        <button aria-label="Game review summary" onClick={onSummary}><Award size={20} /><span>Review</span></button>
      </div>
      <button className="mobile-review-next" title="Next Move (Right Arrow)" onClick={onNext} disabled={!isVariationActive && currentIndex >= positions.length - 1}>Next <ChevronRight size={20} /></button>
    </nav>
  </footer>;
}
