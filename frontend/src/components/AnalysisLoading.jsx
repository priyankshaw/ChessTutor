import { AlertCircle, RotateCcw } from 'lucide-react';
import KingLogo from './KingLogo';

export default function AnalysisLoading({ game, progress, error, onRetry, onCancel }) {
  const { headers = {}, moveCount = 0 } = game || {};
  const total = progress?.total_moves ?? game?.totalMoves ?? Math.ceil(moveCount / 2);
  const completed = progress?.completed_moves ?? 0;
  const determinate = progress?.total_plies > 0;
  const percent = determinate ? Math.floor(100 * progress.completed_plies / progress.total_plies) : 0;

  return <main className="analysis-loading" data-testid="analysis-loading" aria-busy={!error}>
    <section className="analysis-loading-card" aria-labelledby="analysis-loading-title">
      <div className="analysis-loading-board" aria-hidden="true"><KingLogo color="#fff" /></div>
      <h1 id="analysis-loading-title">{error ? 'Review interrupted' : 'Analysing your game'}</h1>
      <p className="analysis-loading-description">{error ? 'Your game is safe. Try the review again.' : 'Finding the best moves and explaining your choices.'}</p>
      {moveCount > 0 && <div className="analysis-loading-game">
        <div><strong title={headers.White}>{headers.White || 'White'}</strong><span>vs</span><strong title={headers.Black}>{headers.Black || 'Black'}</strong></div>
        <small>{total} moves</small>
      </div>}
      {error ? <>
        <p role="alert" className="analysis-loading-error"><AlertCircle size={18} aria-hidden="true" />{error}</p>
        <button className="analysis-loading-retry" onClick={onRetry}><RotateCcw size={18} /> Try again</button>
      </> : <>
        <div className="analysis-loading-bar" data-determinate={determinate} role="progressbar" aria-label="Game analysis progress"
          aria-valuemin={determinate ? 0 : undefined} aria-valuemax={determinate ? 100 : undefined}
          aria-valuenow={determinate ? percent : undefined} aria-valuetext={total ? `${completed} of ${total} moves analysed` : undefined}>
          <span style={determinate ? { width: `${percent}%` } : undefined} />
        </div>
        <p role="status" className="analysis-loading-status" data-testid="analysis-progress-count">{total ? <><strong>{completed} / {total}</strong> moves analysed</> : 'Preparing your review…'}</p>
        <p className="analysis-loading-hint">{determinate && progress.completed_plies === progress.total_plies ? 'Finishing your review…' : 'Your review will open when ready.'}</p>
      </>}
      <button className="analysis-loading-cancel" onClick={onCancel}>{error ? 'Back to workspace' : 'Cancel'}</button>
    </section>
  </main>;
}
