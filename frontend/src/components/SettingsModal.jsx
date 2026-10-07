import React from 'react';
import { X, Sliders, Volume2, Cpu, Sparkles } from 'lucide-react';
import { soundFx } from '../utils/sound';

export default function SettingsModal({
  isOpen,
  onClose,
  settings,
  onSaveSettings
}) {
  if (!isOpen) return null;

  const handleChange = (key, val) => {
    const updated = { ...settings, [key]: val };
    if (key === 'soundEnabled') {
      soundFx.enabled = val;
    }
    onSaveSettings(updated);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-sm">
      <div className="w-full max-w-md max-h-[calc(100dvh-32px)] bg-[#262421] border border-[#3d3a34] rounded-2xl shadow-2xl overflow-y-auto text-gray-100">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-[#3d3a34] bg-[#1e1d1a]">
          <h2 className="text-base font-black flex items-center gap-2">
            <Sliders className="w-4 h-4 text-[#81b64c]" />
            Engine & Analysis Settings
          </h2>
          <button onClick={onClose} className="p-1 rounded-lg text-gray-400 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Settings Body */}
        <div className="p-6 space-y-5 text-xs">
          {/* Stockfish Engine Depth */}
          <div>
            <div className="flex justify-between font-bold mb-1">
              <span className="flex items-center gap-1.5">
                <Cpu className="w-4 h-4 text-[#81b64c]" />
                Stockfish Engine Depth: {settings.depth}
              </span>
              <span className="text-gray-400">
                {settings.depth <= 10 ? 'Fast' : settings.depth <= 14 ? 'Standard' : 'Deep GM'}
              </span>
            </div>
            <input
              type="range"
              min="8"
              max="20"
              step="1"
              value={settings.depth}
              onChange={(e) => handleChange('depth', parseInt(e.target.value, 10))}
              className="w-full accent-[#81b64c] cursor-pointer"
            />
            <div className="flex justify-between text-[10px] text-gray-500 mt-1">
              <span>8 (Instant)</span>
              <span>14 (Recommended)</span>
              <span>20 (Deep)</span>
            </div>
          </div>

          {/* Explanation Mode */}
          <label className="flex items-center justify-between gap-4 pt-2 border-t border-[#3d3a34] cursor-pointer">
            <div>
              <div className="font-bold">Complete explanation</div>
              <div className="text-[10px] text-gray-400 mt-1">Connect moves to their purpose, threats, and named pieces. Uncheck for short summaries.</div>
            </div>
            <input type="checkbox" aria-label="Complete explanation" checked={!!settings.completeExplanation}
              onChange={(e) => handleChange('completeExplanation', e.target.checked)}
              className="w-4 h-4 shrink-0 accent-[#81b64c] cursor-pointer" />
          </label>

          <label className="flex items-center justify-between gap-4 pt-2 border-t border-[#3d3a34] cursor-pointer">
            <div>
              <div className="font-bold">Use piece names</div>
              <div className="text-[10px] text-gray-400 mt-1">Read moves in words: “Knight to b4” or “King captures on b4”.</div>
            </div>
            <input type="checkbox" aria-label="Use piece names" checked={!!settings.usePieceNames}
              onChange={(e) => handleChange('usePieceNames', e.target.checked)}
              className="w-4 h-4 shrink-0 accent-[#81b64c] cursor-pointer" />
          </label>

          {/* Sound Toggle */}
          <div className="flex items-center justify-between pt-2 border-t border-[#3d3a34]">
            <div className="flex items-center gap-2">
              <Volume2 className="w-4 h-4 text-yellow-400" />
              <div>
                <div className="font-bold">Chess Sound Effects</div>
                <div className="text-[10px] text-gray-400">Move clicks, captures, check, and blunder sounds</div>
              </div>
            </div>
            <input
              type="checkbox"
              checked={settings.soundEnabled}
              onChange={(e) => handleChange('soundEnabled', e.target.checked)}
              className="w-4 h-4 accent-[#81b64c] cursor-pointer"
            />
          </div>

          {/* Optional AI Coach Section */}
          <div className="pt-3 border-t border-[#3d3a34] space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-blue-400" />
                <div>
                  <div className="font-bold text-gray-200">Optional AI Coach Enrichment</div>
                  <div className="text-[10px] text-gray-400">
                    Grandmaster heuristics work 100% offline free by default. Toggle this to add LLM voice.
                  </div>
                </div>
              </div>
              <input
                type="checkbox"
                checked={settings.useAi}
                onChange={(e) => handleChange('useAi', e.target.checked)}
                className="w-4 h-4 accent-[#81b64c] cursor-pointer"
              />
            </div>

            {settings.useAi && (
              <div className="space-y-3 p-3 bg-[#1e1d1a] rounded-xl border border-[#383531]">
                {/* AI Provider */}
                <div className="flex gap-4">
                  <label className="flex items-center gap-1.5 cursor-pointer">
                    <input
                      type="radio"
                      name="aiProvider"
                      checked={settings.aiProvider === 'ollama'}
                      onChange={() => handleChange('aiProvider', 'ollama')}
                      className="accent-[#81b64c]"
                    />
                    <span className="font-bold">Local Ollama</span>
                  </label>
                  <label className="flex items-center gap-1.5 cursor-pointer">
                    <input
                      type="radio"
                      name="aiProvider"
                      checked={settings.aiProvider === 'gemini'}
                      onChange={() => handleChange('aiProvider', 'gemini')}
                      className="accent-[#81b64c]"
                    />
                    <span className="font-bold">Free Gemini API</span>
                  </label>
                </div>

                {settings.aiProvider === 'ollama' ? (
                  <>
                    <div>
                      <label className="block text-[11px] text-gray-400 mb-1 font-semibold">
                        Ollama Endpoint URL:
                      </label>
                      <input
                        type="text"
                        value={settings.ollamaUrl}
                        onChange={(e) => handleChange('ollamaUrl', e.target.value)}
                        placeholder="http://localhost:11434"
                        className="w-full px-3 py-1.5 bg-[#141412] border border-[#3d3a34] rounded-lg text-gray-200"
                      />
                    </div>
                    <div>
                      <label className="block text-[11px] text-gray-400 mb-1 font-semibold">
                        Model Name:
                      </label>
                      <input
                        type="text"
                        value={settings.ollamaModel}
                        onChange={(e) => handleChange('ollamaModel', e.target.value)}
                        placeholder="llama3.2 or qwen2.5"
                        className="w-full px-3 py-1.5 bg-[#141412] border border-[#3d3a34] rounded-lg text-gray-200"
                      />
                    </div>
                  </>
                ) : (
                  <div>
                    <label className="block text-[11px] text-gray-400 mb-1 font-semibold">
                      Free Gemini API Key:
                    </label>
                    <input
                      type="password"
                      value={settings.geminiApiKey || ''}
                      onChange={(e) => handleChange('geminiApiKey', e.target.value)}
                      placeholder="Paste free Gemini key from AI Studio"
                      className="w-full px-3 py-1.5 bg-[#141412] border border-[#3d3a34] rounded-lg text-gray-200"
                    />
                  </div>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Footer */}
        <div className="flex justify-end p-4 bg-[#1e1d1a] border-t border-[#3d3a34]">
          <button
            onClick={onClose}
            className="px-5 py-2 bg-[#81b64c] hover:bg-[#72a142] text-black font-extrabold text-xs rounded-xl shadow"
          >
            Save & Done
          </button>
        </div>
      </div>
    </div>
  );
}
