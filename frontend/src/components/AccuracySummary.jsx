import React from 'react';
import { Trophy, BookOpen, Play, Zap, ThumbsUp, User } from 'lucide-react';

const BADGES = [
  { key: 'brilliant', name: 'Brilliant', symbol: '!!', color: '#1baca6' },
  { key: 'great', name: 'Great Move', symbol: '!', color: '#5c8bb0' },
  { key: 'best', name: 'Best Move', symbol: '★', color: '#81b64c' },
  { key: 'excellent', name: 'Excellent', symbol: '👍', color: '#96bc4b' },
  { key: 'good', name: 'Good', symbol: '✓', color: '#96bc4b' },
  { key: 'book', name: 'Book Move', symbol: '📖', color: '#d5a47e' },
  { key: 'forced', name: 'Forced', symbol: '➔', color: '#6b7280' },
  { key: 'inaccuracy', name: 'Inaccuracy', symbol: '?!', color: '#f0c15c' },
  { key: 'mistake', name: 'Mistake', symbol: '?', color: '#e58f2a' },
  { key: 'miss', name: 'Miss', symbol: '✕', color: '#ee6655' },
  { key: 'blunder', name: 'Blunder', symbol: '??', color: '#ca3431' },
];

export default function AccuracySummary({
  headers = {},
  accuracy = { white: 0, black: 0, white_performance: 0, black_performance: 0 },
  counts = { white: {}, black: {} },
  opening = { name: 'Unknown Opening', eco: '' },
  onStartReview,
  mobile = false
}) {
  const whiteName = headers.White || 'White';
  const blackName = headers.Black || 'Black';
  const result = headers.Result || '';

  if (mobile) return <section className="mobile-review-summary" data-testid="mobile-review-summary">
    <div className="mobile-summary-players">
      <span className="mobile-summary-label">Players</span>
      {[['white', whiteName], ['black', blackName]].map(([side, name]) => <div key={side} className={`mobile-summary-player mobile-summary-${side}`}>
        <strong title={name}>{name}</strong>
        <div className={`mobile-summary-avatar ${accuracy[side] > accuracy[side === 'white' ? 'black' : 'white'] ? 'mobile-summary-leader' : ''}`}><User size={34} /></div>
        <small>{headers[side === 'white' ? 'WhiteElo' : 'BlackElo'] || (side === 'white' ? 'White' : 'Black')}</small>
      </div>)}
    </div>
    <div className="mobile-summary-accuracy">
      <strong className="mobile-summary-label">Accuracy</strong>
      <b className="mobile-summary-white">{accuracy.white}<small>%</small></b>
      <b className="mobile-summary-black">{accuracy.black}<small>%</small></b>
    </div>
    <table className="mobile-summary-counts" aria-label="Move classifications for each player">
      <colgroup><col /><col /><col /><col /></colgroup>
      <thead className="sr-only"><tr><th>Move quality</th><th>{whiteName}</th><th>Badge</th><th>{blackName}</th></tr></thead>
      <tbody>{BADGES.map(badge => <tr key={badge.key}>
        <th scope="row">{badge.name}</th>
        <td style={{ color: badge.color }}>{counts.white?.[badge.key] || 0}</td>
        <td><span className="mobile-summary-badge" style={{ background: badge.color }}>{badge.key === 'book' ? <BookOpen size={17} /> : badge.key === 'excellent' ? <ThumbsUp size={17} fill="currentColor" /> : badge.symbol}</span></td>
        <td style={{ color: badge.color }}>{counts.black?.[badge.key] || 0}</td>
      </tr>)}</tbody>
    </table>
    <div className="mobile-summary-rating">
      <strong className="mobile-summary-label" title="Estimated performance for this game, not official Elo">Est. rating</strong>
      <b className="mobile-summary-white">{accuracy.white_performance || '—'}</b>
      <b className="mobile-summary-black">{accuracy.black_performance || '—'}</b>
    </div>
    {onStartReview && <div className="mobile-summary-start"><button data-testid="start-mobile-review" onClick={onStartReview}><Play size={18} fill="currentColor" aria-hidden="true" /><span>Start Review</span></button></div>}
  </section>;

  return (
    <div className="bg-[#262421] p-5 rounded-2xl border border-[#3d3a34] shadow-2xl text-gray-100 space-y-5">
      {/* Opening & Result Header */}
      <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[#3d3a34]">
        <div className="flex items-center gap-2">
          <BookOpen className="w-4 h-4 text-[#d5a47e]" />
          <span className="text-xs font-bold text-gray-200">
            {opening.name} {opening.eco && `(${opening.eco})`}
          </span>
        </div>
        {result && (
          <span className="text-xs font-black px-2.5 py-0.5 rounded-full bg-black/40 text-yellow-400 border border-yellow-500/30">
            Result: {result}
          </span>
        )}
      </div>

      {/* Accuracy & Estimated Performance Scorecards */}
      <div className="grid grid-cols-2 gap-4">
        {/* White Card */}
        <div className="bg-[#1f1e1b] p-4 rounded-xl border border-[#33312c] flex flex-col justify-between space-y-2">
          <div className="flex items-center justify-between">
            <div className="text-xs font-bold text-gray-300 flex items-center gap-1.5 truncate">
              <span className="w-2.5 h-2.5 rounded-full bg-white border border-gray-400 shrink-0" />
              <span className="truncate">{whiteName}</span>
            </div>
            {accuracy.white >= accuracy.black && (
              <Trophy className="w-5 h-5 text-yellow-400 shrink-0" />
            )}
          </div>
          <div>
            <div className="text-3xl font-black text-white tracking-tight">
              {accuracy.white}%
            </div>
            <div className="flex items-center gap-1 text-[11px] text-gray-400 font-semibold mt-0.5">
              <span>Accuracy estimate</span>
            </div>
            {accuracy.white_performance && (
              <div className="inline-flex items-center gap-1 px-2 py-0.5 mt-2 rounded bg-[#2b271d] text-[#f0c15c] text-[11px] font-bold border border-[#524424]">
                <Zap className="w-3 h-3" />
                ~{accuracy.white_performance} Performance
              </div>
            )}
          </div>
        </div>

        {/* Black Card */}
        <div className="bg-[#1f1e1b] p-4 rounded-xl border border-[#33312c] flex flex-col justify-between space-y-2">
          <div className="flex items-center justify-between">
            <div className="text-xs font-bold text-gray-300 flex items-center gap-1.5 truncate">
              <span className="w-2.5 h-2.5 rounded-full bg-black border border-gray-600 shrink-0" />
              <span className="truncate">{blackName}</span>
            </div>
            {accuracy.black > accuracy.white && (
              <Trophy className="w-5 h-5 text-yellow-400 shrink-0" />
            )}
          </div>
          <div>
            <div className="text-3xl font-black text-white tracking-tight">
              {accuracy.black}%
            </div>
            <div className="flex items-center gap-1 text-[11px] text-gray-400 font-semibold mt-0.5">
              <span>Accuracy estimate</span>
            </div>
            {accuracy.black_performance && (
              <div className="inline-flex items-center gap-1 px-2 py-0.5 mt-2 rounded bg-[#2b271d] text-[#f0c15c] text-[11px] font-bold border border-[#524424]">
                <Zap className="w-3 h-3" />
                ~{accuracy.black_performance} Performance
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Move Breakdown Matrix */}
      <div className="overflow-x-auto bg-[#1e1d1a] rounded-xl border border-[#33312c] p-2">
        <table className="w-full text-xs">
          <thead>
            <tr className="text-gray-400 border-b border-[#33312c]">
              <th className="py-1.5 px-2 text-left font-bold">Classification</th>
              <th className="py-1.5 px-2 text-center font-bold">White</th>
              <th className="py-1.5 px-2 text-center font-bold">Black</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#2a2824]">
            {BADGES.map((b) => {
              const wCount = counts.white?.[b.key] || 0;
              const bCount = counts.black?.[b.key] || 0;
              return (
                <tr key={b.key} className="hover:bg-black/20 transition-colors">
                  <td className="py-1.5 px-2 flex items-center gap-2">
                    <span
                      className="inline-flex items-center justify-center w-5 h-5 rounded-full text-[10px] font-black text-white shadow"
                      style={{ backgroundColor: b.color }}
                    >
                      {b.key === 'excellent' || b.symbol === '👍' ? (
                        <ThumbsUp className="w-2.5 h-2.5 text-white fill-white" />
                      ) : (
                        b.symbol
                      )}
                    </span>
                    <span className="text-gray-300 font-medium">{b.name}</span>
                  </td>
                  <td className={`py-1.5 px-2 text-center font-extrabold ${wCount > 0 ? 'text-white' : 'text-gray-600'}`}>
                    {wCount}
                  </td>
                  <td className={`py-1.5 px-2 text-center font-extrabold ${bCount > 0 ? 'text-white' : 'text-gray-600'}`}>
                    {bCount}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Start Review Primary CTA Button */}
      {onStartReview && (
        <button
          onClick={onStartReview}
          className="w-full py-3 bg-[#81b64c] hover:bg-[#72a142] text-black font-black text-xs uppercase tracking-wider rounded-xl transition-all shadow-lg flex items-center justify-center gap-2 active:scale-98"
        >
          <Play className="w-4 h-4 fill-black" />
          Start Move-by-Move Review
        </button>
      )}
    </div>
  );
}
