import React, { lazy, Suspense, useState, useEffect, useCallback, useMemo } from 'react';
import { 
  RotateCcw, Sliders, FolderOpen, RefreshCw, Volume2, VolumeX, 
  ChevronLeft, ChevronRight, Play, Palette, AlertCircle, Home,
  Award, Eye, Sun, Moon, Globe, Sparkles,
  BookOpen, MoreHorizontal, X
} from 'lucide-react';
import { Chess } from 'chess.js';
import ChessBoard from './components/ChessBoard';
import EvaluationBar from './components/EvaluationBar';
import EvaluationGraph from './components/EvaluationGraph';
import CoachPanel from './components/CoachPanel';
import MoveList from './components/MoveList';
import AccuracySummary from './components/AccuracySummary';
import ImportModal from './components/ImportModal';
import SettingsModal from './components/SettingsModal';
import KingLogo from './components/KingLogo';
import PlayerBar from './components/PlayerBar';
import PgnActions from './components/PgnActions';
import MobileCoach from './components/MobileCoach';
import MobileReviewControls from './components/MobileReviewControls';
import useMobileLayout from './hooks/useMobileLayout';
import useResponsiveBoard from './hooks/useResponsiveBoard';
import useWorkspaceNavigation, { useWorkspaceState } from './hooks/useWorkspaceNavigation';
import { calculateMaterial } from './utils/material';
import { soundFx } from './utils/sound';
import { API_BASE } from './config';

const OpeningExplorer = lazy(() => import('./components/OpeningExplorer'));
const PlayVsAI = lazy(() => import('./components/PlayVsAI'));

function WorkspaceLoading() {
  return <div role="status" className="p-6 text-sm text-gray-400">Loading workspace…</div>;
}

const DEFAULT_SETTINGS = {
  depth: 16,
  soundEnabled: true,
  theme: 'green', // 'green' | 'wood' | 'ocean'
  useAi: false,
  completeExplanation: false,
  usePieceNames: false,
  aiProvider: 'ollama',
  ollamaUrl: 'http://localhost:11434',
  ollamaModel: 'llama3.2',
  geminiApiKey: ''
};

const START_FEN = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';

export default function App() {
  const isMobile = useMobileLayout();
  const navigation = useWorkspaceNavigation();
  const { mode, navigate } = navigation;
  const isAiMode = mode === 'ai';
  const isExplorerMode = mode === 'openings';
  const scope = mode === 'live' ? 'live' : 'review';
  const [hasAiWorkspace, setHasAiWorkspace] = useState(false);
  const [savedGameData, setGameData, setGameForScope] = useWorkspaceState(scope, null);
  const gameData = mode === 'home' ? null : savedGameData;
  const [currentIndex, setCurrentIndex, setIndexForScope] = useWorkspaceState(scope, -1);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [analysisError, setAnalysisError] = useState('');
  
  // Interactive Variation / Exploration State
  // { branchIndex: number, positions: Array<Pos>, index: number } | null
  const [activeVariation, setActiveVariation, setVariationForScope] = useWorkspaceState(scope, null);
  const [isEvaluatingMove, setIsEvaluatingMove] = useState(false);

  // Right panel active tab: 'review' | 'analysis'
  const [activeTab, setActiveTab, setTabForScope] = useWorkspaceState(scope, 'review');
  const [mobileCoachPage, setMobileCoachPage] = useState(0);
  const [mobileToolsOpen, setMobileToolsOpen] = useState(false);
  const [mobileDetailsOpen, setMobileDetailsOpen] = useState(false);
  const isMobileCoach = isMobile && !!gameData && !isAiMode && !isExplorerMode && activeTab === 'analysis';
  const isMobileSummary = isMobile && !!gameData && mode === 'review' && activeTab === 'review';

  const [isFlipped, setIsFlipped] = useState(false);
  const [showBestMoveArrow, setShowBestMoveArrow] = useState(true);
  const [showPlayedMoveArrow, setShowPlayedMoveArrow] = useState(true);
  const [previewArrows, setPreviewArrows] = useState([]);

  // Board Size State (Persistent)
  const [boardSize, setBoardSize] = useState(() => {
    try {
      const saved = localStorage.getItem('chesstutor_board_size');
      const parsed = Number(saved);
      return Number.isFinite(parsed) && parsed >= 380 && parsed <= 820 ? parsed : 660;
    } catch {
      return 660;
    }
  });

  // Theme Mode: 'dark' | 'light' (Persistent)
  const [themeMode, setThemeMode] = useState(() => {
    try {
      return localStorage.getItem('chesstutor_theme_mode') || 'dark';
    } catch {
      return 'dark';
    }
  });

  useEffect(() => {
    if (themeMode === 'light') {
      document.body.classList.add('theme-light');
    } else {
      document.body.classList.remove('theme-light');
    }
    try {
      localStorage.setItem('chesstutor_theme_mode', themeMode);
    } catch {}
  }, [themeMode]);

  const handleResizeBoard = (newSize) => {
    setBoardSize(newSize);
    try {
      localStorage.setItem('chesstutor_board_size', newSize.toString());
    } catch {}
  };

  const { containerRef: boardColumnRef, size: fittedBoardSize } = useResponsiveBoard(boardSize, isMobileCoach ? 12 : 44, isMobileCoach ? (activeVariation ? 480 : 430) : null);

  // Retry Practice Mode State
  const [isRetryMode, setIsRetryMode] = useState(false);
  const [retryFeedback, setRetryFeedback] = useState(null);

  const [isImportOpen, setIsImportOpen] = useState(false);
  const [importInitialTab, setImportInitialTab] = useState('paste');
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  useEffect(() => {
    if (mode === 'ai') setHasAiWorkspace(true);
    setIsRetryMode(false);
    setPreviewArrows([]);
    setIsImportOpen(false);
    setIsSettingsOpen(false);
    setMobileToolsOpen(false);
    setMobileDetailsOpen(false);
  }, [mode]);
  const [analysisProgress, setAnalysisProgress] = useState(0);
  const [analysisStageText, setAnalysisStageText] = useState('');
  
  const [settings, setSettings] = useState(() => {
    try {
      const saved = localStorage.getItem('chesstutor_settings');
      return saved ? { ...DEFAULT_SETTINGS, ...JSON.parse(saved) } : DEFAULT_SETTINGS;
    } catch {
      return DEFAULT_SETTINGS;
    }
  });

  const saveSettings = (newSettings) => {
    setSettings(newSettings);
    try {
      localStorage.setItem('chesstutor_settings', JSON.stringify(newSettings));
    } catch {}
  };

  // Analyze PGN with Immediate Preview & Live Progress
  const analyzePgn = async (pgn) => {
    if (!pgn || !pgn.trim()) return;
    navigate('review');
    setVariationForScope('review', null);

    setIsAnalyzing(true);
    setAnalysisProgress(4);
    setAnalysisStageText('Phase 1/4: Parsing moves, opening book & ECO theory...');
    setAnalysisError('');
    setIsRetryMode(false);
    setPreviewArrows([]);

    // 1. Immediately Parse PGN on Client for Instant Chessboard Preview
    try {
      const chess = new Chess();
      chess.loadPgn(pgn);
      const headers = chess.header() || {};
      const historyMoves = chess.history({ verbose: true });
      const replay = new Chess(headers.FEN || START_FEN);
      
      const previewPositions = historyMoves.map((m, idx) => {
        const fenBefore = replay.fen();
        replay.move(m);
        const fenAfter = replay.fen();
        return {
          ply: idx + 1,
          move_number: Math.floor(idx / 2) + 1,
          color: m.color === 'w' ? 'white' : 'black',
          san: m.san,
          uci: `${m.from}${m.to}`,
          from_square: m.from,
          to_square: m.to,
          fen_before: fenBefore,
          fen_after: fenAfter,
          classification: { classification: 'book', name: 'Analyzing...', symbol: '⏳', color: '#81b64c' },
          explanation: {
            headline: 'Stockfish 19 NNUE is analyzing this position...',
            why_played: 'Calculating tactical refutations and accuracy score...',
            why_best: 'Deep Multi-PV evaluation in progress...',
            proverb: 'Grandmaster Rule: Develop with tempo and secure king safety.'
          },
          eval: { cp: 0, win_percent: 50.0 }
        };
      });

      if (previewPositions.length > 0) {
        setGameForScope('review', {
          headers,
          positions: previewPositions,
          counts: { white: {}, black: {} },
          accuracy: { white: 0, black: 0, white_performance: 0, black_performance: 0 },
          opening: { name: headers.Opening || headers.ECO || 'Opening in progress', eco: headers.ECO || '' }
        });
        setIndexForScope('review', 0);
      }
    } catch (parseErr) {
      console.warn('Instant PGN preview parse error:', parseErr);
    }

    // 2. Realistic smooth progressive tracker while Stockfish evaluates
    const progressInterval = setInterval(() => {
      setAnalysisProgress(prev => {
        if (prev >= 96) return prev;
        let increment = 1;
        if (prev < 20) {
          increment = Math.random() * 2.5 + 2.0;
          setAnalysisStageText('Phase 1/4: Parsing moves, opening book & ECO theory...');
        } else if (prev < 50) {
          increment = Math.random() * 2.0 + 1.2;
          setAnalysisStageText('Phase 2/4: Stockfish 19 NNUE deep tactical search (multi-PV)...');
        } else if (prev < 75) {
          increment = Math.random() * 1.5 + 0.8;
          setAnalysisStageText('Phase 3/4: Assessing positional imbalances & tactical refutations...');
        } else if (prev < 90) {
          increment = Math.random() * 0.8 + 0.4;
          setAnalysisStageText('Phase 4/4: Mapping Grandmaster principles & CAPS2 accuracy...');
        } else {
          increment = Math.random() * 0.3 + 0.1;
          setAnalysisStageText('Phase 4/4: Finalizing move classifications & score curves...');
        }
        return Math.min(96, prev + increment);
      });
    }, 300);

    // 3. Deep Stockfish Evaluation on Backend
    try {
      const res = await fetch(`${API_BASE}/api/analyze`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          pgn,
          depth: settings.depth,
          use_ai: settings.useAi,
          ollama_url: settings.ollamaUrl,
          ollama_model: settings.ollamaModel,
          gemini_api_key: settings.geminiApiKey
        })
      });

      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || 'Analysis failed');
      }

      const data = await res.json();
      clearInterval(progressInterval);
      setAnalysisProgress(100);
      setAnalysisStageText('Complete! Finalizing interactive review...');
      setGameForScope('review', data);
      setIndexForScope('review', 0);
      setTabForScope('review', 'review');
    } catch (e) {
      setAnalysisError(e.message || 'Error communicating with analysis engine.');
    } finally {
      clearInterval(progressInterval);
      setIsAnalyzing(false);
      setTimeout(() => {
        setAnalysisProgress(0);
        setAnalysisStageText('');
      }, 500);
    }
  };

  // Navigate to move index (supports main game and variation clicks)
  const handleSelectIndex = useCallback((idx) => {
    if (activeVariation) {
      const branchIdx = activeVariation.branchIndex;
      // If user clicks a move in the variation:
      if (idx > branchIdx) {
        const varIdx = idx - branchIdx - 1;
        if (varIdx >= 0 && varIdx < activeVariation.positions.length) {
          setActiveVariation(prev => ({ ...prev, index: varIdx }));
          return;
        }
      }
      // If user clicks a move before or at the branch point:
      // Exit variation and return to that move in the main game!
      setActiveVariation(null);
    }

    setIsRetryMode(false);
    setRetryFeedback(null);
    setPreviewArrows([]);

    if (idx < 0) {
      setCurrentIndex(-1);
      return;
    }
    if (!gameData?.positions || gameData.positions.length === 0) return;
    const clamped = Math.max(0, Math.min(gameData.positions.length - 1, idx));
    setCurrentIndex(clamped);
    setActiveTab(prev => prev === 'openings' ? 'openings' : 'analysis');

    const pos = gameData.positions[clamped];
    if (pos && settings.soundEnabled) {
      const c = pos.classification?.classification;
      if (c === 'brilliant') soundFx.playBrilliant();
      else if (c === 'blunder') soundFx.playBlunder();
      else if (pos.san?.includes('+') || pos.san?.includes('#')) soundFx.playCheck();
      else if (pos.san?.includes('x')) soundFx.playCapture();
      else soundFx.playMove();
    }
  }, [activeVariation, gameData, settings.soundEnabled, setActiveVariation, setActiveTab, setCurrentIndex]);

  // Variation-aware step backward (Left Arrow / Prev Button)
  const handleNavPrev = useCallback(() => {
    if (activeVariation) {
      if (activeVariation.index > 0) {
        setActiveVariation(prev => ({ ...prev, index: prev.index - 1 }));
      } else {
        // At start of variation: step back returns to original game branch point!
        setCurrentIndex(activeVariation.branchIndex);
        setActiveVariation(null);
      }
      return;
    }
    if (currentIndex >= 0) {
      handleSelectIndex(currentIndex - 1);
    }
  }, [activeVariation, currentIndex, handleSelectIndex, setActiveVariation, setCurrentIndex]);

  // Variation-aware step forward (Right Arrow / Next Button)
  const handleNavNext = useCallback(() => {
    if (activeVariation) {
      if (activeVariation.index < activeVariation.positions.length - 1) {
        setActiveVariation(prev => ({ ...prev, index: prev.index + 1 }));
      }
      return;
    }
    if (gameData && currentIndex < gameData.positions.length - 1) {
      handleSelectIndex(currentIndex + 1);
    }
  }, [activeVariation, gameData, currentIndex, handleSelectIndex, setActiveVariation]);

  const handleNavFirst = useCallback(() => {
    setActiveVariation(null);
    handleSelectIndex(-1);
  }, [handleSelectIndex, setActiveVariation]);

  const handleNavLast = useCallback(() => {
    setActiveVariation(null);
    if (gameData?.positions?.length) {
      handleSelectIndex(gameData.positions.length - 1);
    }
  }, [gameData, handleSelectIndex, setActiveVariation]);

  // Key moments navigation
  const keyMomentIndices = useMemo(() => {
    if (!gameData?.positions) return [];
    return gameData.positions
      .map((p, i) => ({ index: i, type: p.classification?.classification }))
      .filter(item => ['blunder', 'mistake', 'miss', 'brilliant'].includes(item.type))
      .map(item => item.index);
  }, [gameData]);

  const handleNextKeyMoment = () => {
    if (!keyMomentIndices.length) return;
    const next = keyMomentIndices.find(i => i > currentIndex);
    if (next !== undefined) {
      handleSelectIndex(next);
    } else {
      handleSelectIndex(keyMomentIndices[0]);
    }
  };

  const handlePrevKeyMoment = () => {
    if (!keyMomentIndices.length) return;
    const prev = [...keyMomentIndices].reverse().find(i => i < currentIndex);
    if (prev !== undefined) {
      handleSelectIndex(prev);
    } else {
      handleSelectIndex(keyMomentIndices[keyMomentIndices.length - 1]);
    }
  };

  // Retry Practice Mode handlers
  const handleStartRetry = () => {
    setIsRetryMode(true);
    setRetryFeedback(null);
  };

  const handleMakeMoveInPractice = async (fromSq, toSq) => {
    if (!currentPos) return;
    const moveUci = `${fromSq}${toSq}`;
    const bestUci = currentPos.best_move?.uci;

    try {
      const res = await fetch(`${API_BASE}/api/check-solution`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          fen: currentPos.fen_before,
          move_uci: moveUci,
          best_move_uci: bestUci
        })
      });
      const data = await res.json();
      setRetryFeedback(data);
      if (data.is_best) {
        if (settings.soundEnabled) soundFx.playBrilliant();
      } else {
        if (settings.soundEnabled) soundFx.playBlunder();
      }
    } catch {
      setRetryFeedback({ is_best: false, message: 'Could not verify move.' });
    }
  };

  const handleShowSolution = () => {
    if (!currentPos) return;
    const bestFrom = currentPos.best_move?.uci?.substring(0, 2);
    const bestTo = currentPos.best_move?.uci?.substring(2, 4);
    if (bestFrom && bestTo) {
      setPreviewArrows([{ from: bestFrom, to: bestTo, kind: 'best', isDashed: false }]);
      setRetryFeedback({
        is_best: true,
        message: `Solution: ${currentPos.best_move.san}`
      });
    }
  };

  const handlePreviewLine = (line, source = 'best') => {
    if (!currentPos || !line?.length) return;
    const chess = new Chess(currentPos.fen_before);
    const prefix = activeVariation ? activeVariation.positions.slice(0, activeVariation.index) : [];
    const positions = [];
    for (const san of line) {
      const fenBefore = chess.fen();
      const moveNumber = chess.moveNumber();
      let move;
      try { move = chess.move(san); } catch { break; }
      const sourceSteps = source === 'played'
        ? [{ san: currentPos.san, text: currentPos.explanation?.why_played, complete_text: currentPos.explanation?.complete_why_played }, ...(currentPos.explanation?.refutation_steps || [])]
        : source === 'best' ? currentPos.explanation?.best_steps || []
          : currentPos.explanation?.complete_evidence?.find(idea => idea.line.join(' ') === line.join(' '))?.steps || [];
      const step = sourceSteps[positions.length];
      positions.push({
        ply: (moveNumber - 1) * 2 + (move.color === 'w' ? 1 : 2),
        move_number: moveNumber, color: move.color === 'w' ? 'white' : 'black', san: move.san,
        uci: `${move.from}${move.to}${move.promotion || ''}`, from_square: move.from, to_square: move.to,
        fen_before: fenBefore, fen_after: chess.fen(), isVariation: true,
        classification: { classification: 'book', name: source === 'purpose' ? 'Illustration' : 'Engine line', symbol: '•', color: '#5c8bb0' },
        explanation: { why_played: step?.text || (source === 'proof' || source === 'purpose' ? 'Verified illustration; replies may vary.' : 'Engine continuation.'), complete_why_played: step?.complete_text },
      });
    }
    if (!positions.length) return;
    setIsRetryMode(false);
    setPreviewArrows([]);
    setActiveVariation({ branchIndex: activeVariation ? activeVariation.branchIndex : currentIndex - 1,
      positions: [...prefix, ...positions], index: prefix.length });
    setActiveTab('analysis');
  };

  // Start Clean Live Play / Free Board
  const handleStartLiveBoard = useCallback(() => {
    navigate('live');
    setIsRetryMode(false);
    setPreviewArrows([]);
    setGameForScope('live', previous => previous || {
      headers: {
        White: 'Live White',
        Black: 'Live Black',
        Event: 'Live Analysis',
        Date: new Date().toISOString().split('T')[0]
      },
      positions: [],
      counts: { white: {}, black: {} },
      accuracy: { white: 100, black: 100, white_performance: 0, black_performance: 0 },
      opening: { name: 'Starting Position', eco: '' }
    });
    setTabForScope('live', 'analysis');
  }, [navigate, setGameForScope, setTabForScope]);

  // ---------- Opening Explorer (isolated mode: own move list, no engine eval) ----------
  const [explorerMoves, setExplorerMoves] = useState([]);
  const [explorerIndex, setExplorerIndex] = useState(0);
  // Which side the user is learning: 'both' | 'white' | 'black'
  const [explorerPerspective, setExplorerPerspective] = useState('both');

  const goHome = () => navigate('home');

  const handleExplorerPerspective = useCallback((side) => {
    setExplorerPerspective(side);
    // Learning as Black: board turns so Black is at the bottom
    if (side === 'black') setIsFlipped(true);
    else if (side === 'white') setIsFlipped(false);
  }, []);

  const handleStartOpeningExplorer = useCallback(() => navigate('openings'), [navigate]);

  const handleLoadOpeningLine = useCallback((sanList) => {
    setIsRetryMode(false);
    setPreviewArrows([]);
    const list = Array.isArray(sanList) ? sanList : [];
    setExplorerMoves(list);
    setExplorerIndex(0);
    navigate('openings');
  }, [navigate]);

  // Board state derived from explorer line
  const explorerBoard = useMemo(() => {
    const c = new Chess();
    let last = null;
    for (const san of explorerMoves.slice(0, explorerIndex)) {
      try {
        const m = c.move(san);
        last = `${m.from}${m.to}`;
      } catch {
        break;
      }
    }
    return { fen: c.fen(), lastUci: last };
  }, [explorerMoves, explorerIndex]);

  const explorerPlaySan = useCallback((san) => {
    const c = new Chess(explorerBoard.fen);
    let m;
    try { m = c.move(san); } catch { return; }
    if (!m) return;
    if (settings.soundEnabled) {
      if (m.san.includes('+') || m.san.includes('#')) soundFx.playCheck();
      else if (m.san.includes('x')) soundFx.playCapture();
      else soundFx.playMove();
    }
    setPreviewArrows([]);
    // Same move as next in line: just step forward (keeps rest of the line)
    if (explorerMoves[explorerIndex] === m.san) {
      setExplorerIndex(explorerIndex + 1);
      return;
    }
    setExplorerMoves([...explorerMoves.slice(0, explorerIndex), m.san]);
    setExplorerIndex(explorerIndex + 1);
  }, [explorerBoard.fen, explorerMoves, explorerIndex, settings.soundEnabled]);

  const explorerBoardMove = useCallback((fromSq, toSq) => {
    const c = new Chess(explorerBoard.fen);
    if (explorerPerspective !== 'both' && (c.turn() === 'w' ? 'white' : 'black') !== explorerPerspective) return;
    let m;
    try { m = c.move({ from: fromSq, to: toSq, promotion: 'q' }); } catch { return; }
    if (m) explorerPlaySan(m.san);
  }, [explorerBoard.fen, explorerPlaySan, explorerPerspective]);

  const explorerGoTo = useCallback((i) => {
    setPreviewArrows([]);
    setExplorerIndex(Math.max(0, Math.min(explorerMoves.length, i)));
  }, [explorerMoves.length]);

  // Compute current position (Variation-aware)
  const currentPos = useMemo(() => {
    if (mode === 'home') return null;
    if (activeVariation) {
      return activeVariation.positions[activeVariation.index] || null;
    }
    if (currentIndex >= 0 && gameData?.positions) {
      return gameData.positions[currentIndex] || null;
    }
    return null;
  }, [activeVariation, currentIndex, gameData, mode]);

  // A second explanation is useful only when the engine recommends a different move.
  const hasBestAlternative = !!currentPos?.best_move?.san && (
    currentPos.uci && currentPos.best_move.uci
      ? currentPos.uci !== currentPos.best_move.uci
      : currentPos.san !== currentPos.best_move.san
  );

  // Compute current FEN (Variation-aware)
  const currentFen = useMemo(() => {
    if (activeVariation) {
      return currentPos ? currentPos.fen_after : START_FEN;
    }
    if (isRetryMode) {
      return currentPos ? currentPos.fen_before : START_FEN;
    }
    if (currentIndex === -1) {
      return START_FEN;
    }
    return currentPos ? currentPos.fen_after : START_FEN;
  }, [activeVariation, isRetryMode, currentIndex, currentPos]);

  // Combined positions for display in MoveList and EvaluationGraph (includes active variation moves)
  const displayPositions = useMemo(() => {
    if (!gameData?.positions) return [];
    if (!activeVariation) return gameData.positions;

    const branchIdx = activeVariation.branchIndex;
    const base = branchIdx >= 0 ? gameData.positions.slice(0, branchIdx + 1) : [];
    return [...base, ...activeVariation.positions];
  }, [gameData, activeVariation]);

  // Combined index for display in MoveList and EvaluationGraph
  const displayIndex = useMemo(() => {
    if (!activeVariation) return currentIndex;
    const branchIdx = activeVariation.branchIndex;
    return branchIdx + 1 + activeVariation.index;
  }, [activeVariation, currentIndex]);

  // User interactive move on board (Branch variation or play live)
  const handleUserMakeMove = useCallback(async (fromSq, toSq) => {
    if (isRetryMode) {
      handleMakeMoveInPractice(fromSq, toSq);
      return;
    }

    const turn = currentFen.split(' ')[1];
    const isPromotion = (
      (turn === 'w' && fromSq[1] === '7' && toSq[1] === '8') ||
      (turn === 'b' && fromSq[1] === '2' && toSq[1] === '1')
    );

    let moveObj = null;
    let chessInstance = null;
    try {
      chessInstance = new Chess(currentFen);
      moveObj = chessInstance.move({
        from: fromSq,
        to: toSq,
        promotion: isPromotion ? 'q' : undefined
      });
    } catch {
      return;
    }
    if (!moveObj || !chessInstance) return;

    const moveUci = `${fromSq}${toSq}${moveObj.promotion || ''}`;

    // Play move sound immediately
    if (settings.soundEnabled) {
      if (moveObj.san.includes('#') || moveObj.san.includes('+')) soundFx.playCheck();
      else if (moveObj.san.includes('x')) soundFx.playCapture();
      else soundFx.playMove();
    }

    // CASE 1: Main Game Advance (if move matches next original game move)
    if (gameData && !activeVariation && gameData.headers?.Event !== 'Live Analysis') {
      const nextPos = gameData.positions[currentIndex + 1];
      if (nextPos && (nextPos.uci === moveUci || nextPos.san === moveObj.san)) {
        handleSelectIndex(currentIndex + 1);
        return;
      }
    }

    const nextFen = chessInstance.fen();
    const moveColor = moveObj.color === 'w' ? 'white' : 'black';
    const nextMoveNum = parseInt(currentFen.split(' ')[5] || '1', 10);

    // CASE 2: Live Play / Free Board Mode (Instant 0ms UI update)
    if (!gameData || gameData.headers?.Event === 'Live Analysis') {
      const basePositions = currentIndex >= 0 ? (gameData?.positions || []).slice(0, currentIndex + 1) : [];
      const nextPly = basePositions.length + 1;
      const newIndex = basePositions.length;
      const prevEval = currentPos?.eval || { cp: 0, mate: null, win_percent: 50.0, best_win_percent: 50.0, white_cp: 0, white_win_percent: 50.0 };

      const optimisticPos = {
        ply: nextPly,
        move_number: nextMoveNum,
        color: moveColor,
        san: moveObj.san,
        uci: moveUci,
        from_square: fromSq,
        to_square: toSq,
        fen_before: currentFen,
        fen_after: nextFen,
        classification: { classification: 'best', name: 'Evaluating...', symbol: '⏳', color: '#81b64c' },
        eval: { ...prevEval },
        best_move: { uci: moveUci, san: moveObj.san },
        explanation: { headline: 'Stockfish 19 NNUE is analyzing this position...' }
      };

      setGameData(prev => ({
        headers: prev?.headers || {
          White: 'Live White',
          Black: 'Live Black',
          Event: 'Live Analysis',
          Date: new Date().toISOString().split('T')[0]
        },
        positions: [...basePositions, optimisticPos],
        counts: prev?.counts || { white: {}, black: {} },
        accuracy: prev?.accuracy || { white: 100, black: 100, white_performance: 0, black_performance: 0 },
        opening: prev?.opening || { name: 'Live Analysis', eco: '' }
      }));
      setCurrentIndex(newIndex);
      setActiveTab(prev => prev === 'openings' ? 'openings' : 'analysis');

      // Asynchronous background evaluation with opening book history
      const historySan = basePositions.map(p => p.san);
      setIsEvaluatingMove(true);
      fetch(`${API_BASE}/api/evaluate-move`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          fen_before: currentFen,
          move_uci: moveUci,
          history_san: historySan
        })
      })
      .then(res => res.ok ? res.json() : null)
      .then(evalData => {
        if (!evalData) return;
        setGameData(prev => {
          if (!prev || !prev.positions) return prev;
          const copy = [...prev.positions];
          if (copy[newIndex] && copy[newIndex].uci === moveUci) {
            copy[newIndex] = {
              ...copy[newIndex],
              ...evalData,
              ply: nextPly,
              move_number: nextMoveNum,
              color: moveColor
            };
            const updatedOpening = (evalData.opening && evalData.opening.name && evalData.opening.name !== 'Custom / Unnamed Opening')
              ? evalData.opening
              : prev.opening;
            return { ...prev, positions: copy, opening: updatedOpening };
          }
          return prev;
        });

        if (settings.soundEnabled) {
          const c = evalData.classification?.classification;
          if (c === 'brilliant') soundFx.playBrilliant();
          else if (c === 'blunder') soundFx.playBlunder();
        }
      })
      .catch(err => console.error('Live move eval error:', err))
      .finally(() => setIsEvaluatingMove(false));

      return;
    }

    // CASE 3: In a loaded game, alternate move played -> CREATE or EXTEND VARIATION (Instant 0ms UI update)
    if (activeVariation) {
      const baseVar = activeVariation.positions.slice(0, activeVariation.index + 1);
      const curVarPos = baseVar[baseVar.length - 1];
      const nextPly = curVarPos ? curVarPos.ply + 1 : ((nextMoveNum - 1) * 2 + (moveColor === 'white' ? 1 : 2));
      const varIndex = baseVar.length;

      const prevEval = currentPos?.eval || { cp: 0, mate: null, win_percent: 50.0, best_win_percent: 50.0, white_cp: 0, white_win_percent: 50.0 };

      const optimisticPos = {
        ply: nextPly,
        move_number: nextMoveNum,
        color: moveColor,
        san: moveObj.san,
        uci: moveUci,
        from_square: fromSq,
        to_square: toSq,
        fen_before: currentFen,
        fen_after: nextFen,
        classification: { classification: 'best', name: 'Evaluating...', symbol: '⏳', color: '#81b64c' },
        eval: { ...prevEval },
        best_move: { uci: moveUci, san: moveObj.san },
        explanation: { headline: 'Stockfish 19 NNUE is analyzing variation...' },
        isVariation: true
      };

      setActiveVariation(prev => ({
        ...prev,
        positions: [...baseVar, optimisticPos],
        index: varIndex
      }));
      setActiveTab(prev => prev === 'openings' ? 'openings' : 'analysis');

      const branchMoves = gameData?.positions && activeVariation?.branchIndex >= 0
        ? gameData.positions.slice(0, activeVariation.branchIndex + 1).map(p => p.san)
        : [];
      const varMoves = baseVar.map(p => p.san);
      const historySan = [...branchMoves, ...varMoves];

      setIsEvaluatingMove(true);
      fetch(`${API_BASE}/api/evaluate-move`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          fen_before: currentFen,
          move_uci: moveUci,
          history_san: historySan
        })
      })
      .then(res => res.ok ? res.json() : null)
      .then(evalData => {
        if (!evalData) return;
        setActiveVariation(prev => {
          if (!prev || !prev.positions) return prev;
          const copy = [...prev.positions];
          if (copy[varIndex] && copy[varIndex].uci === moveUci) {
            copy[varIndex] = {
              ...copy[varIndex],
              ...evalData,
              ply: nextPly,
              move_number: nextMoveNum,
              color: moveColor,
              isVariation: true
            };
            return { ...prev, positions: copy };
          }
          return prev;
        });
        if (evalData.opening && evalData.opening.name && evalData.opening.name !== 'Custom / Unnamed Opening') {
          setGameData(prev => prev ? { ...prev, opening: evalData.opening } : prev);
        }
        if (settings.soundEnabled) {
          const c = evalData.classification?.classification;
          if (c === 'brilliant') soundFx.playBrilliant();
          else if (c === 'blunder') soundFx.playBlunder();
        }
      })
      .catch(err => console.error('Variation eval error:', err))
      .finally(() => setIsEvaluatingMove(false));
    } else {
      const basePly = currentIndex >= 0 ? gameData.positions[currentIndex].ply : 0;
      const nextPly = basePly + 1;

      const prevEval = currentPos?.eval || { cp: 0, mate: null, win_percent: 50.0, best_win_percent: 50.0, white_cp: 0, white_win_percent: 50.0 };

      const optimisticPos = {
        ply: nextPly,
        move_number: nextMoveNum,
        color: moveColor,
        san: moveObj.san,
        uci: moveUci,
        from_square: fromSq,
        to_square: toSq,
        fen_before: currentFen,
        fen_after: nextFen,
        classification: { classification: 'best', name: 'Evaluating...', symbol: '⏳', color: '#81b64c' },
        eval: { ...prevEval },
        best_move: { uci: moveUci, san: moveObj.san },
        explanation: { headline: 'Stockfish 19 NNUE is analyzing variation...' },
        isVariation: true
      };

      setActiveVariation({
        branchIndex: currentIndex,
        positions: [optimisticPos],
        index: 0
      });
      setActiveTab(prev => prev === 'openings' ? 'openings' : 'analysis');

      const branchMoves = currentIndex >= 0 && gameData?.positions
        ? gameData.positions.slice(0, currentIndex + 1).map(p => p.san)
        : [];
      const historySan = branchMoves;

      setIsEvaluatingMove(true);
      fetch(`${API_BASE}/api/evaluate-move`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          fen_before: currentFen,
          move_uci: moveUci,
          history_san: historySan
        })
      })
      .then(res => res.ok ? res.json() : null)
      .then(evalData => {
        if (!evalData) return;
        setActiveVariation(prev => {
          if (!prev || !prev.positions) return prev;
          const copy = [...prev.positions];
          if (copy[0] && copy[0].uci === moveUci) {
            copy[0] = {
              ...copy[0],
              ...evalData,
              ply: nextPly,
              move_number: nextMoveNum,
              color: moveColor,
              isVariation: true
            };
            return { ...prev, positions: copy };
          }
          return prev;
        });
        if (evalData.opening && evalData.opening.name && evalData.opening.name !== 'Custom / Unnamed Opening') {
          setGameData(prev => prev ? { ...prev, opening: evalData.opening } : prev);
        }
        if (settings.soundEnabled) {
          const c = evalData.classification?.classification;
          if (c === 'brilliant') soundFx.playBrilliant();
          else if (c === 'blunder') soundFx.playBlunder();
        }
      })
      .catch(err => console.error('Variation eval error:', err))
      .finally(() => setIsEvaluatingMove(false));
    }
  }, [currentFen, isRetryMode, gameData, activeVariation, currentIndex, settings.soundEnabled, handleSelectIndex,
    setActiveTab, setCurrentIndex, setActiveVariation, setGameData, currentPos, handleMakeMoveInPractice]);

  // Keyboard navigation
  useEffect(() => {
    const handleKeyDown = (e) => {
      if (mobileToolsOpen) {
        if (e.key === 'Escape') setMobileToolsOpen(false);
        return;
      }
      if (e.altKey || e.ctrlKey || e.metaKey || isImportOpen || isSettingsOpen || mode === 'home'
        || ['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName)
        || (e.target.tagName === 'BUTTON' && [' ', 'Enter'].includes(e.key))) return;
      if (isAiMode) {
        if (e.key.toLowerCase() === 'f' && e.target.tagName !== 'SELECT') setIsFlipped(value => !value);
        return;
      }

      if (isExplorerMode) {
        if (e.key === 'ArrowRight') { e.preventDefault(); explorerGoTo(explorerIndex + 1); }
        else if (e.key === 'ArrowLeft') { e.preventDefault(); explorerGoTo(explorerIndex - 1); }
        else if (e.key === 'ArrowUp') { e.preventDefault(); explorerGoTo(0); }
        else if (e.key === 'ArrowDown') { e.preventDefault(); explorerGoTo(explorerMoves.length); }
        else if (e.key.toLowerCase() === 'f') setIsFlipped(f => !f);
        return;
      }

      if (e.key === 'ArrowRight') {
        e.preventDefault();
        handleNavNext();
      } else if (e.key === 'ArrowLeft') {
        e.preventDefault();
        handleNavPrev();
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        handleNavFirst();
      } else if (e.key === 'ArrowDown') {
        e.preventDefault();
        handleNavLast();
      } else if (e.key === 'Escape') {
        if (activeVariation) {
          e.preventDefault();
          setActiveVariation(null);
        }
      } else if (e.key === ' ') {
        e.preventDefault();
        handleNavNext();
      } else if (e.key.toLowerCase() === 'f') {
        setIsFlipped(f => !f);
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [handleNavNext, handleNavPrev, handleNavFirst, handleNavLast, activeVariation, isExplorerMode, explorerGoTo, explorerIndex, explorerMoves.length, isAiMode, isImportOpen, isSettingsOpen, mobileToolsOpen, mode, setActiveVariation]);

  // Board source: explorer line or game/analysis
  const boardFen = mode === 'home' ? START_FEN : isExplorerMode ? explorerBoard.fen : currentFen;

  const materialData = useMemo(() => {
    return calculateMaterial(boardFen);
  }, [boardFen]);

  const isWhiteTurn = useMemo(() => {
    if (!boardFen) return true;
    return boardFen.split(' ')[1] === 'w';
  }, [boardFen]);

  const lastMoveUci = isExplorerMode ? explorerBoard.lastUci : (isRetryMode ? null : currentPos?.uci);
  const bestMoveUci = isExplorerMode || isRetryMode ? null : currentPos?.best_move?.uci;
  const classification = isExplorerMode || isRetryMode ? null : currentPos?.classification;
  const threatMove = useMemo(() => {
    if (isExplorerMode || isRetryMode || !['inaccuracy', 'mistake', 'miss', 'blunder'].includes(currentPos?.classification?.classification)) return null;
    const reply = currentPos.explanation?.refutation_steps?.[0];
    if (!reply?.san || !currentPos.fen_after) return null;
    try {
      const board = new Chess(currentPos.fen_after);
      const move = board.move(reply.san);
      // A quiet engine reply is not automatically a threat. Highlight captures or checks only.
      return move.captured || board.isCheck() ? { from: move.from, to: move.to, san: move.san } : null;
    } catch {
      return null;
    }
  }, [currentPos, isExplorerMode, isRetryMode]);

  return (
    <div className="app-shell min-h-screen text-gray-100 flex flex-col font-sans" data-mobile-review={isMobileCoach ? 'coach' : isMobileSummary ? 'summary' : undefined}>
      {/* Top Header Bar (Glassmorphic) */}
      {isMobile ? <header className="mobile-app-header">
        <button aria-label="Go back" onClick={() => {
          setMobileToolsOpen(false);
          if (isMobileCoach && mode === 'review') setActiveTab('review');
          else if (navigation.canBack) navigation.back();
          else goHome();
        }}><ChevronLeft size={26} /></button>
        <button className="mobile-app-title" onClick={goHome} aria-label="ChessTutor home">{{ home: 'ChessTutor', ai: 'Play vs AI', review: 'Game Review', live: 'Live Analysis', openings: 'Openings' }[mode]}</button>
        <div><button aria-label="More options" aria-expanded={mobileToolsOpen} onClick={() => { setMobileDetailsOpen(false); setMobileToolsOpen(open => !open); }}><MoreHorizontal size={23} /></button><button title="Engine Settings" aria-label="Engine Settings" onClick={() => setIsSettingsOpen(true)}><Sliders size={21} /></button></div>
      </header> : (
      <header className="app-header sticky top-0 z-50 backdrop-blur-md select-none">
        <button onClick={goHome} aria-label="ChessTutor home" className="app-brand flex items-center gap-3 text-left">
          <div className="flex items-center justify-center w-10 h-10 rounded-2xl bg-gradient-to-br from-[#81b64c] to-[#689938] shadow-lg shadow-[#81b64c]/20 border border-white/20">
            <KingLogo className="w-6 h-6 text-black drop-shadow-sm" color="#161512" />
          </div>
          <div>
            <h1 className="text-sm font-black tracking-tight text-white flex items-center gap-2">
              ChessTutor
              <span className="inline-flex items-center gap-1.5 text-[10px] font-black uppercase px-2 py-0.5 rounded-full bg-[#81b64c]/15 text-[#81b64c] border border-[#81b64c]/30">
                <span className="relative flex h-1.5 w-1.5">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-[#81b64c] opacity-75"></span>
                  <span className="relative inline-flex rounded-full h-1.5 w-1.5 bg-[#81b64c]"></span>
                </span>
                Stockfish 19 NNUE
              </span>
            </h1>
            <p className="text-[10px] text-gray-400 font-medium">Grandmaster Game Review & Move Explanation</p>
          </div>
        </button>

        {/* Action Controls */}
        <div className="header-controls flex items-center gap-2">
          {/* Quick Board Size Presets */}
          <div className="board-presets hidden xl:flex items-center bg-[#22201c] rounded-xl p-0.5 border border-[#38352f] text-[11px] font-bold">
            {[460, 560, 660, 760].map((sz, idx) => (
              <button
                key={sz}
                onClick={() => handleResizeBoard(sz)}
                className={`px-2 py-1 rounded-lg transition-all ${
                  boardSize === sz ? 'bg-[#81b64c] text-black shadow-sm' : 'text-gray-400 hover:text-white'
                }`}
                title={`Board Size: ${sz}px`}
              >
                {['S', 'M', 'L', 'XL'][idx]}
              </button>
            ))}
          </div>

          <button
            onClick={handleStartOpeningExplorer}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl border transition-all shadow-sm active:scale-95 text-xs font-bold ${
              isExplorerMode
                ? 'bg-[#d5a47e] text-black border-[#d5a47e]'
                : 'bg-[#22201c] hover:bg-[#2c2924] text-white border-[#38352f] hover:border-[#d5a47e]/60'
            }`}
            title="Explore 3,800+ Chess Openings & Variations"
          >
            <BookOpen className={`w-4 h-4 ${isExplorerMode ? 'text-black' : 'text-[#d5a47e]'}`} />
            <span className="hidden sm:inline">Openings</span>
          </button>

          <button
            onClick={handleStartLiveBoard}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-[#22201c] hover:bg-[#2c2924] text-white font-bold text-xs rounded-xl border border-[#38352f] hover:border-[#81b64c]/40 transition-all shadow-sm active:scale-95"
            title="Start Live Board & Free Play"
          >
            <Sparkles className="w-4 h-4 text-[#81b64c]" />
            <span className="hidden sm:inline">Live Board</span>
          </button>

          <button
            onClick={() => setIsImportOpen(true)}
            title="Import game"
            className="flex items-center gap-1.5 px-3.5 py-1.5 bg-[#81b64c] hover:bg-[#72a142] text-black font-black text-xs rounded-xl transition-all shadow-md shadow-[#81b64c]/20 active:scale-95"
          >
            <FolderOpen className="w-4 h-4" />
            <span>Import</span>
          </button>

          {/* Theme Mode Toggle (Dark / Light) */}
          <button
            onClick={() => setThemeMode(m => m === 'dark' ? 'light' : 'dark')}
            className="p-2 rounded-xl bg-[#22201c] hover:bg-[#2c2924] text-gray-300 border border-[#38352f] transition-all active:scale-95"
            title={`Toggle Theme Mode: currently ${themeMode}`}
          >
            {themeMode === 'dark' ? (
              <Sun className="w-4 h-4 text-amber-400" />
            ) : (
              <Moon className="w-4 h-4 text-indigo-400" />
            )}
          </button>

          {/* Board Colors / Texture Switcher */}
          <button
            onClick={() => {
              const themes = ['green', 'wood', 'ocean'];
              const next = themes[(themes.indexOf(settings.theme) + 1) % themes.length];
              saveSettings({ ...settings, theme: next });
            }}
            className="p-2 rounded-xl bg-[#22201c] hover:bg-[#2c2924] text-gray-300 border border-[#38352f] transition-all active:scale-95"
            title={`Board Colors: ${settings.theme}`}
          >
            <Palette className="w-4 h-4" />
          </button>

          <button
            onClick={() => setIsFlipped(f => !f)}
            className="p-2 rounded-xl bg-[#22201c] hover:bg-[#2c2924] text-gray-300 border border-[#38352f] transition-all active:scale-95"
            title="Flip Board (F)"
          >
            <RotateCcw className="w-4 h-4" />
          </button>

          <button
            onClick={() => saveSettings({ ...settings, soundEnabled: !settings.soundEnabled })}
            className="p-2 rounded-xl bg-[#22201c] hover:bg-[#2c2924] text-gray-300 border border-[#38352f] transition-all active:scale-95"
            title="Toggle Sound"
          >
            {settings.soundEnabled ? <Volume2 className="w-4 h-4 text-yellow-400" /> : <VolumeX className="w-4 h-4" />}
          </button>

          <button
            onClick={() => setIsSettingsOpen(true)}
            className="p-2 rounded-xl bg-[#22201c] hover:bg-[#2c2924] text-gray-300 border border-[#38352f] transition-all active:scale-95"
            title="Engine Settings"
          >
            <Sliders className="w-4 h-4" />
          </button>
        </div>
      </header>
      )}

      {isMobile && mobileToolsOpen && <div className="mobile-tools-backdrop" onClick={() => setMobileToolsOpen(false)}>
        <section role="dialog" aria-modal="true" aria-label="Game options" className="mobile-tools" onClick={event => event.stopPropagation()}>
          <div className="mobile-tools-title"><strong>{mobileDetailsOpen ? 'Move details' : 'Game options'}</strong><button aria-label="Close options" onClick={() => setMobileToolsOpen(false)}><X size={22} /></button></div>
          {mobileDetailsOpen ? <CoachPanel currentPosition={currentPos} completeExplanation={settings.completeExplanation} usePieceNames={settings.usePieceNames}
            nextPlayedPosition={!activeVariation ? gameData?.positions[currentIndex + 1] : null}
            onPreviewLine={(...args) => { setMobileToolsOpen(false); handlePreviewLine(...args); }}
            isRetryMode={isRetryMode} onStartRetry={() => { setMobileToolsOpen(false); handleStartRetry(); }}
            onCancelRetry={() => { setIsRetryMode(false); setRetryFeedback(null); }} retryFeedback={retryFeedback} onShowSolution={handleShowSolution}
            onPrevKeyMoment={handlePrevKeyMoment} onNextKeyMoment={handleNextKeyMoment} /> : <>
          {gameData && <PgnActions gameData={gameData} variation={activeVariation} />}
          {currentPos && <button onClick={() => setMobileDetailsOpen(true)}>Why &amp; compare lines</button>}
          {gameData && <button title="First Move (Up Arrow)" onClick={() => { handleNavFirst(); setMobileToolsOpen(false); }}>Go to first move</button>}
          {gameData && <button title="Last Move (Down Arrow)" onClick={() => { handleNavLast(); setMobileToolsOpen(false); }}>Go to last move</button>}
          <button onClick={() => { setIsFlipped(value => !value); setMobileToolsOpen(false); }}>Flip board</button>
          <button title="Import game" onClick={() => { setImportInitialTab('paste'); setIsImportOpen(true); setMobileToolsOpen(false); }}>Import a game</button>
          <button onClick={() => { setThemeMode(value => value === 'dark' ? 'light' : 'dark'); setMobileToolsOpen(false); }}>Switch to {themeMode === 'dark' ? 'light' : 'dark'} theme</button>
          {gameData && <button onClick={() => { setActiveTab(activeTab === 'analysis' ? 'review' : 'analysis'); setMobileToolsOpen(false); }}>{activeTab === 'analysis' ? 'Game summary' : 'Move coach'}</button>}
          </>}
        </section>
      </div>}

      {/* Main Analysis Workspace */}
      {!isMobile && (
      <nav className="workspace-navigation" aria-label="Workspace navigation">
        <div className="workspace-history">
          <button aria-label="Go back" disabled={!navigation.canBack} onClick={navigation.back}><ChevronLeft size={17} /><span>Back</span></button>
          <button aria-label="Go forward" disabled={!navigation.canForward} onClick={navigation.forward}><ChevronRight size={17} /><span>Forward</span></button>
        </div>
        <div className="workspace-breadcrumb">
          <button onClick={goHome} aria-label="Home"><Home size={14} /></button>
          <ChevronRight size={12} />
          <span data-testid="workspace-title">{{ home: 'Your workspace', ai: 'Play against AI', review: 'Game review', live: 'Live analysis', openings: 'Opening explorer' }[mode]}</span>
        </div>
      </nav>
      )}
      {!isAiMode && (
      <main className="workspace-layout flex-1 w-full mx-auto">
        {/* Left Column: Board + Advantage Chart */}
        <div ref={boardColumnRef} className="board-column min-w-0 flex flex-col items-center justify-start space-y-4">
          {isMobileCoach && <MobileCoach currentPosition={currentPos} completeExplanation={settings.completeExplanation} usePieceNames={settings.usePieceNames}
            page={hasBestAlternative ? mobileCoachPage : 0} onPageChange={setMobileCoachPage} hasBestAlternative={hasBestAlternative} isRetryMode={isRetryMode} retryFeedback={retryFeedback}
            onStartRetry={handleStartRetry} onCancelRetry={() => { setIsRetryMode(false); setRetryFeedback(null); }} onShowSolution={handleShowSolution} />}
          {/* Analysis Loading & Progress Bar */}
          {isAnalyzing && mode === 'review' && (
            <div 
              style={{ width: `${fittedBoardSize + 44}px`, maxWidth: '100%' }}
              className="p-4 bg-gradient-to-r from-[#1e1d1a] to-[#262421] border-2 border-[#81b64c]/40 rounded-2xl shadow-2xl backdrop-blur-md space-y-2.5 animate-in fade-in duration-300"
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2.5 text-xs font-black text-white">
                  <div className="flex items-center justify-center w-6 h-6 rounded-lg bg-[#81b64c]/20 text-[#81b64c]">
                    <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                  </div>
                  <span>Stockfish 19 NNUE Deep Review</span>
                </div>
                <div className="flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-black/50 border border-[#3d3a34] text-xs font-black text-[#81b64c] font-mono">
                  {Math.round(analysisProgress)}%
                </div>
              </div>

              {/* Animated Progress Bar */}
              <div className="w-full bg-[#12110e] h-2.5 rounded-full overflow-hidden p-0.5 border border-[#302e29] shadow-inner">
                <div
                  className="h-full bg-gradient-to-r from-[#81b64c] via-[#5c8bb0] to-[#1baca6] rounded-full transition-all duration-300 shadow-[0_0_12px_rgba(129,182,76,0.6)]"
                  style={{ width: `${analysisProgress}%` }}
                />
              </div>

              <div className="flex justify-between items-center text-[10px] text-gray-400 font-semibold px-1">
                <span>{analysisStageText || 'Evaluating CAPS2 accuracy & engine recommendations'}</span>
                <span className="font-mono text-gray-500">Depth {settings.depth} • Multi-PV • 4 Threads</span>
              </div>
            </div>
          )}

          {analysisError && (
            <div className="w-full max-w-[660px] flex items-center gap-2 p-3 bg-red-900/30 border border-red-700/50 rounded-2xl text-xs text-red-200">
              <AlertCircle className="w-4 h-4 shrink-0" />
              {analysisError}
            </div>
          )}

          {/* Board Area with flanking Player Cards and Eval Bar */}
          <div className="board-workspace flex flex-col items-center space-y-2.5" style={{ width: `${fittedBoardSize + (isMobileCoach ? 12 : 44)}px`, maxWidth: '100%' }}>
            {/* Variation Alert Banner */}
            {activeVariation && mode !== 'home' && (
              <div className="variation-banner w-full pl-11 animate-in fade-in slide-in-from-top-2 duration-200">
                <div className="flex items-center justify-between px-3.5 py-2.5 bg-gradient-to-r from-amber-500/20 via-[#262421] to-[#1e1d1a] border border-amber-500/50 rounded-xl shadow-lg">
                  <div className="flex items-center gap-2.5">
                    <span className="flex items-center justify-center w-6 h-6 rounded-lg bg-amber-500/30 text-amber-300 font-black text-xs shadow-inner">
                      ⚡
                    </span>
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-black text-amber-300 uppercase tracking-wide">
                          Variation Line
                        </span>
                        <span className="text-[10px] text-gray-400 font-mono">
                          (Move {activeVariation.index + 1} of {activeVariation.positions.length})
                        </span>
                      </div>
                      <p className="text-[11px] text-gray-300">
                        {currentPos?.san ? `${currentPos.move_number}. ${currentPos.san}` : 'Alternative continuation'}
                        {isEvaluatingMove && <span className="ml-2 text-amber-400 animate-pulse font-mono text-[10px]">Analyzing with Stockfish 19...</span>}
                      </p>
                    </div>
                  </div>
                  <button
                    onClick={() => setActiveVariation(null)}
                    className="flex items-center gap-1.5 px-3 py-1.5 bg-[#81b64c] hover:bg-[#72a142] text-black font-black text-xs rounded-lg shadow transition-all active:scale-95"
                    title="Exit variation and return to original game (Esc)"
                  >
                    <span>Return to Game</span>
                    <span className="text-[10px] opacity-75 font-mono">(Esc)</span>
                  </button>
                </div>
              </div>
            )}

            {/* Top Player Card (Aligned with Chessboard) */}
            {!isExplorerMode && gameData?.headers && (
              <div className="board-player-row w-full pl-11">
                <PlayerBar
                  name={isFlipped ? (gameData.headers.White || 'White') : (gameData.headers.Black || 'Black')}
                  rating={isFlipped ? gameData.headers.WhiteElo : gameData.headers.BlackElo}
                  color={isFlipped ? 'white' : 'black'}
                  capturedPieces={isFlipped ? materialData.whiteCaptured : materialData.blackCaptured}
                  advantage={isFlipped ? materialData.whiteDiff : materialData.blackDiff}
                  isToMove={isFlipped ? isWhiteTurn : !isWhiteTurn}
                />
              </div>
            )}

            {/* Board + Calibrated Damped Evaluation Bar */}
            <div className="board-grid grid grid-cols-[32px_minmax(0,1fr)] items-stretch gap-3 w-full">
              <EvaluationBar
                evalData={isExplorerMode ? { white_cp: 0, white_win_percent: 50.0 } : currentPos ? currentPos.eval : (currentIndex === -1 || !gameData?.positions?.length ? { white_cp: 0, white_win_percent: 50.0 } : null)}
                isWhite={currentPos ? currentPos.color === 'white' : true}
                flipped={isFlipped}
                height="100%"
              />

              <ChessBoard
                fen={boardFen}
                lastMoveUci={lastMoveUci}
                bestMoveUci={bestMoveUci}
                threatMove={threatMove}
                classification={classification}
                showBestMoveArrow={showBestMoveArrow}
                showPlayedMoveArrow={showPlayedMoveArrow}
                showThreatMoveArrow={showBestMoveArrow || showPlayedMoveArrow}
                previewArrows={previewArrows}
                flipped={isFlipped}
                theme={settings.theme}
                isInteractive={mode !== 'home'}
                onMakeMove={isExplorerMode ? explorerBoardMove : handleUserMakeMove}
                size={fittedBoardSize}
                onResize={handleResizeBoard}
              />
            </div>

            {/* Bottom Player Card (Aligned with Chessboard) */}
            {!isExplorerMode && gameData?.headers && (
              <div className="board-player-row w-full pl-11">
                <PlayerBar
                  name={isFlipped ? (gameData.headers.Black || 'Black') : (gameData.headers.White || 'White')}
                  rating={isFlipped ? gameData.headers.BlackElo : gameData.headers.WhiteElo}
                  color={isFlipped ? 'black' : 'white'}
                  capturedPieces={isFlipped ? materialData.blackCaptured : materialData.whiteCaptured}
                  advantage={isFlipped ? materialData.blackDiff : materialData.whiteDiff}
                  isToMove={isFlipped ? !isWhiteTurn : isWhiteTurn}
                />
              </div>
            )}

            {/* Move Info & ECO Opening Indicator */}
            {!isExplorerMode && displayPositions?.length > 0 && (
              <div className="board-opening-label w-full pl-11 flex items-center justify-between px-1 text-[11px] text-gray-400 font-semibold">
                <span className="truncate max-w-[280px] text-gray-300 flex items-center gap-1.5" title={gameData?.opening?.name || ''}>
                  <span className="text-[#d5a47e]">📖</span>
                  <span className="truncate font-medium">
                    {activeVariation
                      ? '⚡ Exploring Variation'
                      : `${gameData?.opening?.name || 'Position'}${gameData?.opening?.eco ? ` (${gameData.opening.eco})` : ''}`}
                  </span>
                </span>
                <span className="text-[10px] font-mono text-gray-400 bg-[#1e1d1a] px-2.5 py-0.5 rounded-full border border-[#302e29] shrink-0">
                  Move {currentPos?.move_number || 1} of {displayPositions?.length ? Math.ceil(displayPositions.length / 2) : 1}
                </span>
              </div>
            )}
          </div>

          {/* Advantage Evaluation Graph (Matched to board width) */}
          {!isExplorerMode && displayPositions?.length > 0 && (
            <div style={{ width: `${fittedBoardSize + 44}px`, maxWidth: '100%' }} className="board-evaluation-chart pl-11">
              <EvaluationGraph
                positions={displayPositions}
                currentIndex={displayIndex}
                onSelectIndex={handleSelectIndex}
              />
            </div>
          )}
        </div>

        {/* Right Column: Tabbed Chess.com Review & Analysis Suite */}
        <div className="workspace-panel min-w-0 flex flex-col space-y-3">
          {isExplorerMode ? (
            <Suspense fallback={<WorkspaceLoading />}>
            <OpeningExplorer
              moves={explorerMoves}
              index={explorerIndex}
              perspective={explorerPerspective}
              onPerspective={handleExplorerPerspective}
              flipped={isFlipped}
              onFlip={() => setIsFlipped(f => !f)}
              onPlaySan={explorerPlaySan}
              onGoTo={explorerGoTo}
              onReset={() => { setExplorerMoves([]); setExplorerIndex(0); setPreviewArrows([]); }}
              onLoadLine={handleLoadOpeningLine}
              onHoverMove={(from, to) => setPreviewArrows([{ from, to, color: '#d5a47e', isDashed: false }])}
              onLeaveMove={() => setPreviewArrows([])}
              onClose={goHome}
            />
            </Suspense>
          ) : gameData ? (
            <>
              <div className="review-pgn"><PgnActions gameData={gameData} variation={activeVariation} /></div>
              {/* Tabs Navigation Bar */}
              <div className="review-tabs flex bg-[#1e1d1a] p-1 rounded-xl border border-[#302e29] shadow">
                <button
                  onClick={() => setActiveTab('review')}
                  className={`flex-1 py-2 px-2 text-xs font-black rounded-lg flex items-center justify-center gap-1.5 transition-all ${
                    activeTab === 'review'
                      ? 'bg-[#81b64c] text-black shadow'
                      : 'text-gray-400 hover:text-white'
                  }`}
                >
                  <Award className="w-3.5 h-3.5 shrink-0" />
                  <span>Review</span>
                </button>

                <button
                  onClick={() => setActiveTab('analysis')}
                  className={`flex-1 py-2 px-2 text-xs font-black rounded-lg flex items-center justify-center gap-1.5 transition-all ${
                    activeTab === 'analysis'
                      ? 'bg-[#81b64c] text-black shadow'
                      : 'text-gray-400 hover:text-white'
                  }`}
                >
                  <Eye className="w-3.5 h-3.5 shrink-0" />
                  <span>Coach</span>
                </button>
              </div>

              {/* TAB 1: GAME REVIEW SUMMARY */}
              {activeTab === 'review' && (
                <div className="space-y-4">
                  <AccuracySummary
                    headers={gameData.headers}
                    accuracy={gameData.accuracy}
                    counts={gameData.counts}
                    opening={gameData.opening}
                    mobile={isMobile}
                    onStartReview={() => {
                      setActiveTab('analysis');
                      handleSelectIndex(0);
                    }}
                  />
                </div>
              )}

              {/* TAB 2: MOVE-BY-MOVE COACH & REVIEW */}
              {activeTab === 'analysis' && !isMobileCoach && (
                <div className="space-y-3">
                  <CoachPanel
                    currentPosition={currentPos}
                    completeExplanation={settings.completeExplanation}
                    usePieceNames={settings.usePieceNames}
                    nextPlayedPosition={!activeVariation ? gameData?.positions[currentIndex + 1] : null}
                    showBestMoveArrow={showBestMoveArrow}
                    setShowBestMoveArrow={setShowBestMoveArrow}
                    showPlayedMoveArrow={showPlayedMoveArrow}
                    setShowPlayedMoveArrow={setShowPlayedMoveArrow}
                    onPreviewLine={handlePreviewLine}
                    isRetryMode={isRetryMode}
                    onStartRetry={handleStartRetry}
                    onCancelRetry={() => {
                      setIsRetryMode(false);
                      setRetryFeedback(null);
                    }}
                    retryFeedback={retryFeedback}
                    onShowSolution={handleShowSolution}
                    onPrevKeyMoment={handlePrevKeyMoment}
                    onNextKeyMoment={handleNextKeyMoment}
                  />

                  <MoveList
                    positions={displayPositions}
                    currentIndex={displayIndex}
                    onSelectIndex={handleSelectIndex}
                    onPrev={handleNavPrev}
                    onNext={handleNavNext}
                    onFirst={handleNavFirst}
                    onLast={handleNavLast}
                    isVariationActive={!!activeVariation}
                  />
                </div>
              )}
            </>
          ) : (
            <section className="welcome-panel">
              <div className="welcome-intro">
                <span className="welcome-eyebrow"><span /> YOUR CHESS WORKSPACE</span>
                <h2>Learn. Play.<br /><span>Improve.</span></h2>
                <p>A clearer path to your next better move. Play, review your games, or explore an opening.</p>
              </div>
              <div className="welcome-actions">
                <button data-testid="ai-entry" className="workspace-card workspace-card-featured"
                  onClick={() => navigate('ai')}>
                  <span className="workspace-card-icon"><Play className="w-5 h-5" /></span>
                  <span className="workspace-card-copy"><strong>Play against AI</strong><span>1800–2500 Elo or maximum Stockfish</span></span>
                  <ChevronRight className="workspace-card-chevron w-4 h-4" />
                </button>
                <button onClick={handleStartLiveBoard} className="workspace-card">
                  <span className="workspace-card-icon"><Sparkles className="w-5 h-5" /></span>
                  <span className="workspace-card-copy"><strong>Live Play & Free Analysis</strong><span>Try a move. Get instant engine insight.</span></span>
                  <ChevronRight className="workspace-card-chevron w-4 h-4" />
                </button>
                <button data-testid="import-entry" className="workspace-card"
                  onClick={() => { setImportInitialTab('online'); setIsImportOpen(true); }}>
                  <span className="workspace-card-icon workspace-card-icon-blue"><Globe className="w-5 h-5" /></span>
                  <span className="workspace-card-copy"><strong>Import from Chess.com or Upload PGN</strong><span>Chess.com, Lichess, pasted notation, or a PGN file</span></span>
                  <ChevronRight className="workspace-card-chevron w-4 h-4" />
                </button>
                <button onClick={handleStartOpeningExplorer} className="workspace-card">
                  <span className="workspace-card-icon workspace-card-icon-gold"><BookOpen className="w-5 h-5" /></span>
                  <span className="workspace-card-copy"><strong>Opening Explorer</strong><span>Study 3,800+ named opening lines.</span></span>
                  <ChevronRight className="workspace-card-chevron w-4 h-4" />
                </button>
              </div>
              <div className="welcome-footer"><span className="welcome-status-dot" /> Powered by Stockfish 19 <span>Built for better chess.</span></div>
            </section>
          )}
        </div>
      </main>
      )}

      {isMobileCoach && <MobileReviewControls positions={displayPositions} currentIndex={displayIndex} onSelectIndex={handleSelectIndex}
        onPrev={handleNavPrev} onNext={handleNavNext} isVariationActive={!!activeVariation}
        onSummary={() => setActiveTab('review')} hasBestAlternative={hasBestAlternative && !isRetryMode} onBest={() => { setMobileCoachPage(1); setShowBestMoveArrow(true); }}
        showArrows={showBestMoveArrow || showPlayedMoveArrow} onToggleArrows={() => { const show = !(showBestMoveArrow || showPlayedMoveArrow); setShowBestMoveArrow(show); setShowPlayedMoveArrow(show); }} />}

      {hasAiWorkspace && <div hidden={!isAiMode} className="ai-workspace">
        <Suspense fallback={<WorkspaceLoading />}>
        <PlayVsAI settings={settings} boardSize={boardSize} onResize={handleResizeBoard} onReview={analyzePgn} flipped={isFlipped} onSetFlipped={setIsFlipped} onClose={goHome} />
        </Suspense>
      </div>}

      {/* Modals */}
      <ImportModal
        isOpen={isImportOpen}
        onClose={() => setIsImportOpen(false)}
        onLoadPgn={analyzePgn}
        initialTab={importInitialTab}
      />

      <SettingsModal
        isOpen={isSettingsOpen}
        onClose={() => setIsSettingsOpen(false)}
        settings={settings}
        onSaveSettings={saveSettings}
      />
    </div>
  );
}
