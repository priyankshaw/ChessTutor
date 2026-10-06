# ChessTutor - Grandmaster Chess Analysis & Move Explanation Software

ChessTutor is an intelligent chess game review and analysis software built from the ground up to mirror and enhance the Chess.com Game Review experience. It combines the raw tactical calculation power of **Stockfish 19** with a deterministic **Grandmaster Pedagogical Engine** that explains *why* moves work, *why* mistakes happen, and *what* threats are prevented or allowed.

---

## Key Features

### Play against Stockfish

Click **Play against AI** on the home panel. Choose **1800**, **2000**, **2200**, **2500 Elo**, or **Maximum Stockfish**, then choose White, Black, or Random and start a game. Think time is adjustable from 1 to 30 seconds per move; changes apply to the next game. Click the ChessTutor logo to return home.

The rated opponents use Stockfish's native `UCI_LimitStrength` and `UCI_Elo` controls. These are strength targets, not verified FIDE or Chess.com ratings. Maximum disables strength limiting, sets Skill Level 20, and plays the first move of the engine's principal variation with MultiPV 1. This is the #1 move at the chosen search time; additional search can change it.

Play supports castling, en passant, all four promotion choices, undoing a complete turn, resignation, automatic draw claims once threefold repetition or the fifty-move threshold is reached, PGN download, and **Review game** using the existing tutor. AI searches use a separate Stockfish process so opponent strength cannot change game-review analysis.

Verification: `python -m unittest backend.tests.test_opponent -v`; with the rebuilt server running, `cd frontend` then `node tests/play_ai.mjs`. Set `AI_TEST_URL` to test an alternate server URL.

Review and Coach include **Copy PGN** for the complete game, preserving headers, results, starting positions, and promotions. When exploring an alternative line, **Copy variation PGN** exports that branch separately. If clipboard access is unavailable, the notation opens for manual copying.

Coaching now names the pieces and squares affected by each move: lost or gained defenders, attacks, captures, checks, and blockers shielding valuable pieces. Engine continuations are replayed legally and explained move by move; they are examples rather than assumed forced replies. Regression fixture `backend/tests/data/ai_review.pgn` covers 28.Nd2 and Rc1, including the c3 pawn shielding the c2 queen from the c8 rook.

1. **Chess.com Move Classification**:
   - **Brilliant (!!)**: Sound tactical sacrifices that break open the enemy position or force decisive advantage.
   - **Great (!)**: The single critical move that maintains the initiative or saves the game.
   - **Best (★)**: The engine's highest-evaluated move.
   - **Book (📖)**: Recognized grandmaster opening theory.
   - **Good (✓)**: Solid, playable moves that maintain the balance.
   - **Inaccuracy (?!)**: Minor concessions that yield initiative to the opponent.
   - **Mistake (?)**: Tactical missteps that noticeably shift the evaluation.
   - **Miss (✕)**: Failed to punish an opponent's blunder or seize a decisive tactic.
   - **Blunder (??)**: Severe oversight leading to material loss or a compromised king.

2. **Grandmaster Explanation Engine**:
   - **Why You Played This**: Identifies hanging pieces, allowed pins, enemy forks, open king files, and tactical vulnerabilities.
   - **Why The Best Move Was Superior**: Explains what the move accomplishes (consolidation, king safety, piece development, material gain).
   - **Tactical & Strategic Impact**: Details what the move prevents or allows in the position.
   - **Grandmaster Takeaways**: Concise aphorisms and strategic principles to reinforce chess fundamentals.

3. **Game Import Options**:
   - **Paste PGN**: Paste any game notation from any site or database.
   - **Upload PGN**: Load `.pgn` files from your computer.
   - **Master Classics**: 1-click loading of historic masterpieces:
     - Paul Morphy's Opera Game (1858)
     - Bobby Fischer's Game of the Century (1956)
     - Garry Kasparov's Immortal (1999)
   - **Online Profile Fetcher**: Fetch recent games directly from **Chess.com** or **Lichess** profiles by username.

4. **100% Free & Offline by Default**:
   - Runs completely offline without any internet connection, paid subscriptions, or API keys.
   - Built-in official Stockfish 19 UCI engine binary.
   - Optional AI Coach toggle: Connect to local **Ollama** (e.g. `llama3.2`, `qwen2.5`) or use a free **Google Gemini** API key.

---

## Quick Start

### 1. Launch with One Click
Double-click `start.bat` in the project folder:
```cmd
start.bat
```
This automatically starts the server and opens your browser at:
```
http://localhost:8000
```

### 2. Manual Start (Command Line)
```bash
python run.py
```

---

## Project Structure

```
ChessTutor/
├── backend/
│   ├── bin/
│   │   └── stockfish.exe          # Stockfish 19 UCI binary
│   ├── engine/
│   │   ├── book.py                # ECO Opening database
│   │   ├── classifier.py          # Move classification (!!, !, ★, etc.)
│   │   ├── evaluator.py           # Stockfish evaluation & win% formulas
│   │   ├── explainer.py           # GM Pedagogical Heuristic & AI Coach
│   │   ├── stockfish_manager.py   # Engine binary manager
│   │   └── tactics.py             # Pins, forks, hanging pieces, sacrifices
│   ├── services/
│   │   ├── analyzer.py            # Move-by-move game orchestrator
│   │   └── game_fetcher.py        # Chess.com & Lichess public API fetcher
│   ├── main.py                    # FastAPI server & static file host
│   └── requirements.txt
├── frontend/                      # React 18 + Vite + Tailwind CSS UI
│   ├── src/
│   │   ├── components/
│   │   │   ├── AccuracySummary.jsx
│   │   │   ├── ChessBoard.jsx     # Board with SVG arrow overlays
│   │   │   ├── CoachPanel.jsx     # Chess.com style GM feedback card
│   │   │   ├── EvaluationBar.jsx  # Vertical advantage meter
│   │   │   ├── ImportModal.jsx    # PGN and online profile fetcher
│   │   │   ├── MoveList.jsx       # 2-column notation with badges
│   │   │   └── SettingsModal.jsx  # Depth & AI toggle settings
│   │   ├── utils/
│   │   │   ├── pieces.jsx         # Clean vector SVG pieces
│   │   │   └── sound.js           # Web Audio procedural sound effects
│   │   └── App.jsx
├── run.py                         # Single runner for backend & frontend
├── start.bat                      # Windows 1-click launcher
└── README.md
```

---

## Keyboard Shortcuts

- `→` (Right Arrow): Next move
- `←` (Left Arrow): Previous move
- `↑` (Up Arrow): Start of game
- `↓` (Down Arrow): End of game
- `Space`: Autoplay toggle
- `F`: Flip board orientation (White / Black)
