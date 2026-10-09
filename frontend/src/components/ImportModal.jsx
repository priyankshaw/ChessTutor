import React, { useState, useEffect } from 'react';
import { X, Upload, FileText, Globe, Search, Loader2 } from 'lucide-react';
import { API_BASE } from '../config';

export default function ImportModal({
  isOpen,
  onClose,
  onLoadPgn,
  initialTab = 'paste'
}) {
  const [activeTab, setActiveTab] = useState(initialTab);

  useEffect(() => {
    if (isOpen) {
      setActiveTab(initialTab);
    }
  }, [isOpen, initialTab]);
  const [pgnText, setPgnText] = useState('');
  
  // Online fetcher state
  const [platform, setPlatform] = useState('chesscom'); // 'chesscom' | 'lichess'
  const [username, setUsername] = useState('');
  const [onlineGames, setOnlineGames] = useState([]);
  const [isLoadingOnline, setIsLoadingOnline] = useState(false);
  const [onlineError, setOnlineError] = useState('');

  if (!isOpen) return null;

  const handleFileUpload = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = (event) => {
      const content = event.target?.result;
      if (typeof content === 'string') {
        setPgnText(content);
      }
    };
    reader.readAsText(file);
  };

  const handleFetchOnline = async () => {
    if (!username.trim()) return;
    setIsLoadingOnline(true);
    setOnlineError('');
    setOnlineGames([]);

    try {
      const res = await fetch(`${API_BASE}/api/games/${platform}/${encodeURIComponent(username.trim())}`);
      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || 'Player not found or games unavailable');
      }
      const data = await res.json();
      setOnlineGames(data.games || []);
    } catch (e) {
      setOnlineError(e.message || 'Failed to fetch games.');
    } finally {
      setIsLoadingOnline(false);
    }
  };

  return (
    <div className="import-backdrop fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-sm">
      <div role="dialog" aria-modal="true" aria-labelledby="import-heading" className="import-modal flex flex-col min-w-0 w-full max-w-2xl bg-[#262421] border border-[#3d3a34] rounded-2xl shadow-2xl overflow-hidden">
        {/* Modal Header */}
        <div className="flex shrink-0 items-center justify-between gap-2 px-4 sm:px-6 py-3 border-b border-[#3d3a34] bg-[#1e1d1a]">
          <h2 id="import-heading" className="min-w-0 text-base sm:text-lg font-black text-white">
            Import Chess Game
          </h2>
          <button
            onClick={onClose}
            aria-label="Close import"
            className="shrink-0 p-2 rounded-lg text-gray-400 hover:text-white hover:bg-white/10"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Tabs */}
        <div className="import-tabs shrink-0 border-b border-[#3d3a34] bg-[#1f1e1b]">
          <button
            onClick={() => setActiveTab('paste')}
            aria-pressed={activeTab === 'paste'}
            className={`py-3 px-4 text-xs font-bold border-b-2 flex items-center gap-2 ${
              activeTab === 'paste'
                ? 'border-[#81b64c] text-white'
                : 'border-transparent text-gray-400 hover:text-gray-200'
            }`}
          >
            <FileText className="w-4 h-4" />
            Paste or Upload PGN
          </button>

          <button
            onClick={() => setActiveTab('online')}
            aria-pressed={activeTab === 'online'}
            className={`py-3 px-4 text-xs font-bold border-b-2 flex items-center gap-2 ${
              activeTab === 'online'
                ? 'border-[#81b64c] text-white'
                : 'border-transparent text-gray-400 hover:text-gray-200'
            }`}
          >
            <Globe className="w-4 h-4" />
            Chess.com / Lichess
          </button>
        </div>

        {/* Tab Body */}
        <div className="import-body flex-1 min-h-0 min-w-0 overflow-y-auto p-4 sm:p-6 space-y-4">
          {/* TAB 1: PASTE / UPLOAD */}
          {activeTab === 'paste' && (
            <div className="space-y-4">
              <div>
                <label htmlFor="import-pgn" className="block text-xs font-bold text-gray-300 mb-2">
                  Paste PGN Notation:
                </label>
                <textarea
                  id="import-pgn"
                  value={pgnText}
                  onChange={(e) => setPgnText(e.target.value)}
                  placeholder={`[Event "Casual Game"]\n[White "Player 1"]\n[Black "Player 2"]\n\n1. e4 e5 2. Nf3 Nc6 3. Bc4 ...`}
                  rows={8}
                  className="w-full p-3 font-mono text-xs bg-[#1a1916] border border-[#3d3a34] rounded-xl text-gray-200 focus:outline-none focus:border-[#81b64c]"
                />
              </div>

              <div className="import-pgn-actions flex flex-wrap gap-3 items-center justify-between">
                <label className="flex items-center gap-2 px-4 py-2 bg-[#33312c] hover:bg-[#3d3a34] text-xs font-bold text-gray-200 rounded-xl cursor-pointer transition-colors">
                  <Upload className="w-4 h-4" />
                  Upload .pgn File
                  <input
                    type="file"
                    accept=".pgn"
                    onChange={handleFileUpload}
                    className="hidden"
                  />
                </label>

                <button
                  onClick={() => {
                    if (pgnText.trim()) {
                      onLoadPgn(pgnText);
                      onClose();
                    }
                  }}
                  disabled={!pgnText.trim()}
                  className="px-6 py-2.5 bg-[#81b64c] hover:bg-[#72a142] disabled:opacity-40 text-black font-extrabold text-sm rounded-xl transition-all shadow-lg"
                >
                  Analyze Game
                </button>
              </div>
            </div>
          )}

          {/* TAB 2: CHESS.COM & LICHESS FETCHER */}
          {activeTab === 'online' && (
            <div className="space-y-4">
              <form className="import-online-form" onSubmit={event => { event.preventDefault(); if (!isLoadingOnline) handleFetchOnline(); }}>
                <select
                  aria-label="Chess platform"
                  value={platform}
                  onChange={(e) => setPlatform(e.target.value)}
                  className="bg-[#1a1916] border border-[#3d3a34] text-xs font-bold text-gray-200 rounded-xl px-3 py-2"
                >
                  <option value="chesscom">Chess.com</option>
                  <option value="lichess">Lichess.org</option>
                </select>

                <input
                  aria-label="Player username"
                  type="text"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="Enter player username..."
                  className="min-w-0 w-full px-3 py-2 bg-[#1a1916] border border-[#3d3a34] rounded-xl text-xs text-gray-200 focus:outline-none focus:border-[#81b64c]"
                />

                <button
                  type="submit"
                  disabled={isLoadingOnline || !username.trim()}
                  className="px-4 py-2 bg-[#81b64c] hover:bg-[#72a142] disabled:opacity-40 text-black font-bold text-xs rounded-xl flex items-center justify-center gap-1.5"
                >
                  {isLoadingOnline ? <Loader2 className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
                  Fetch
                </button>
              </form>

              {onlineError && (
                <div role="alert" className="import-error p-3 bg-red-900/30 border border-red-700/50 rounded-xl text-xs text-red-200">
                  {onlineError}
                </div>
              )}

              {/* Online games list */}
              <div className="import-games space-y-2">
                {onlineGames.map((g, idx) => (
                  <div
                    key={idx}
                    className="import-game p-3 bg-[#1f1e1b] hover:bg-[#2d2b27] border border-[#33312c] rounded-xl transition-colors"
                  >
                    <div className="import-game-info">
                      <div className="text-xs font-bold text-white">
                        {g.white} ({g.white_rating || '?'}) vs {g.black} ({g.black_rating || '?'})
                      </div>
                      <div className="text-[11px] text-gray-400 mt-0.5">
                        {g.time_class} • {g.result}
                      </div>
                    </div>
                    <button
                      onClick={() => {
                        onLoadPgn(g.pgn);
                        onClose();
                      }}
                      className="px-3 py-2 bg-[#81b64c] text-black font-bold text-xs rounded-lg"
                    >
                      Analyze
                    </button>
                  </div>
                ))}
                {onlineGames.length === 0 && !isLoadingOnline && (
                  <div className="text-center py-8 text-xs text-gray-500">
                    Enter a username to browse recent online games.
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
