import React, { useEffect, useRef, useState } from 'react';
import { Copy, Check, X } from 'lucide-react';
import { buildAnalysisPgn } from '../utils/pgn';

export default function PgnActions({ gameData, variation }) {
  const [copied, setCopied] = useState('');
  const [manualPgn, setManualPgn] = useState('');
  const [error, setError] = useState('');
  const timer = useRef(null);
  useEffect(() => () => clearTimeout(timer.current), []);

  const copy = async (includeVariation) => {
    setError('');
    let pgn;
    try { pgn = buildAnalysisPgn(gameData, includeVariation ? variation : null); }
    catch { setError('Could not export this game. Reload the PGN and try again.'); return; }
    try {
      await navigator.clipboard.writeText(pgn);
      setCopied(includeVariation ? 'variation' : 'game');
      clearTimeout(timer.current);
      timer.current = setTimeout(() => setCopied(''), 2200);
    } catch {
      // Keep export usable when clipboard permission or browser support is absent.
      setManualPgn(pgn);
    }
  };

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#38352f] bg-[#22201c] px-3 py-2" data-testid="pgn-actions">
        <span className="text-xs font-semibold text-gray-400">Game notation</span>
        <div className="flex flex-wrap gap-2">
          <button onClick={() => copy(false)} className="flex items-center gap-1.5 rounded-lg bg-[#34372b] px-3 py-2 text-xs font-bold text-[#c1dfa4] hover:bg-[#454d36]" aria-label="Copy PGN">
            {copied === 'game' ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
            {copied === 'game' ? 'Copied!' : 'Copy PGN'}
          </button>
          {variation && <button aria-label="Copy variation PGN" onClick={() => copy(true)} className="rounded-lg border border-[#454139] px-3 py-2 text-xs font-bold text-amber-200">
            {copied === 'variation' ? 'Copied!' : 'Copy variation PGN'}
          </button>}
        </div>
        {error && <p role="alert" className="w-full text-xs text-red-300">{error}</p>}
      </div>
      {manualPgn && <div className="fixed inset-0 z-[60] flex items-center justify-center bg-black/75 p-4">
        <section role="dialog" aria-label="Copy game notation" className="w-full max-w-xl space-y-3 rounded-2xl border border-[#454139] bg-[#22201c] p-5">
          <div className="flex items-center justify-between gap-2"><h3 className="font-bold">Copy PGN</h3><button aria-label="Close PGN" onClick={() => setManualPgn('')}><X className="h-5 w-5" /></button></div>
          <p className="text-xs text-gray-400">Clipboard access is unavailable. Select the notation below and copy it.</p>
          <textarea aria-label="PGN notation" readOnly value={manualPgn} rows={10} className="w-full rounded-xl border border-[#454139] bg-[#161512] p-3 font-mono text-xs" onFocus={event => event.target.select()} />
        </section>
      </div>}
    </>
  );
}
