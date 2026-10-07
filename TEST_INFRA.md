# ChessTutor Testing Infrastructure & Quality Assurance Specification

> Historical calibration specification. See [the current testing guide](docs/TESTING.md) for the supported regression and browser verification workflow.

## 1. Testing Philosophy & Core Principles

ChessTutor employs an **opaque-box, requirement-driven testing methodology** designed to achieve mathematical and behavioral parity with Chess.com Game Review across all rating tiers (from 350 beginner to 3500+ Super Grandmaster).

### Principles:
1. **Opaque-Box & Requirement-Driven**: Tests assert on observable inputs, outputs, invariants, and interface contracts rather than internal implementation details. If internal algorithms are refactored, tests should remain stable while detecting any functional regression.
2. **Authoritative Ground-Truth Anchoring**: Expected classifications, accuracy scores, and performance ratings are anchored directly to real, empirical Chess.com Game Review outputs from verified games (`ORIGINAL_REQUEST.md`).
3. **Deterministic & Network-Independent**: All benchmark test games are serialized with complete PGNs and assertions in `backend/tests/data/benchmark_games.json`. Tests execute offline without network requests, API rate limits, or external dependencies.
4. **Multi-Perspective Verification**: The system is validated from both algorithmic correctness (engine CLI benchmarks) and user-facing presentation (live headless browser rendering).

---

## 2. Four-Tier Testing Methodology

The test suite is structured into four distinct tiers, progressing from algorithmic primitives to complete end-to-end browser interactions:

```
┌─────────────────────────────────────────────────────────────┐
│  Tier 4: Live Headless Browser E2E Suite                     │
│  (Puppeteer, DOM Inspection, Eval Bar Stability, UI Dials)  │
├─────────────────────────────────────────────────────────────┤
│  Tier 3: 11 Ground Truth Benchmark Regression Suite          │
│  (tools/benchmark_11_games.py, 11 Games, Elo Bands)       │
├─────────────────────────────────────────────────────────────┤
│  Tier 2: Service Contracts & Data Pipeline Integration       │
│  (GameAnalyzer, white_mate Normalization, Elo Extraction)   │
├─────────────────────────────────────────────────────────────┤
│  Tier 1: Unit Invariants & Algorithmic Logic                 │
│  (detect_sacrifice, is_recapture, PV follow-up, CAPS2)      │
└─────────────────────────────────────────────────────────────┘
```

### Tier 1: Unit Invariants & Algorithmic Primitives
- **Tactical Sacrifice Detection (`backend/engine/tactics.py`)**:
  - Distinguishes active sacrifices (moved piece lands on attacked square with net loss >= 150 cp) and passive sacrifices (high-value piece left en prise).
  - Explicitly rejects routine trades (Bxc3+ trading B for N), in-check king evasions, and recaptures.
  - Verifies that `is_recapture` only triggers when capturing the exact piece that captured on the previous move.
- **Principal Variation (PV) Tactical Follow-up**:
  - Verifies that sacrifices lead to forced checkmate in PV or material recovery / decisive advantage (>= +3.0) within 3–5 plies.
- **Accuracy Calculation & Saturation Prevention (`backend/engine/classifier.py`)**:
  - Non-saturating CAPS2 scoring that penalizes large centipawn drops in winning positions (+3.0 to +10.0 pawns) rather than giving 100% accuracy.

### Tier 2: Service Contracts & Data Pipeline Integration
- **Perspective Normalization (`backend/services/analyzer.py` & `backend/main.py`)**:
  - Evaluates both White POV and side-to-move POV.
  - Generates `white_mate`: positive for White mate, negative for Black mate, and 0 for delivered checkmate.
  - Generates `white_cp` and `white_win_percent` (clamped between 3.0% and 97.0%).
- **PGN Elo Extraction & Contextual Rating**:
  - Parses player and opponent Elo headers (`WhiteElo`, `BlackElo`).
  - Passes ratings to `estimate_performance_rating` to anchor performance estimation.

### Tier 3: 11 Ground Truth Benchmark Regression Suite
- **Dataset (`backend/tests/data/benchmark_games.json`)**:
  - 11 complete games representing 4 rating bands:
    1. Beginner / Novice (370–520 Elo): Games 6, 7, 8
    2. Intermediate / Club (750–930 Elo): Games 1, 2, 3, 11
    3. Grandmaster / Super GM (3000–3400+ Elo): Games 4, 5, 9, 10
- **Regression Runner (`tools/benchmark_11_games.py`)**:
  - Executes full game reviews using local Stockfish 19 NNUE.
  - Asserts on specific critical moves, rating ranges, accuracy ranges, and overall classification agreement.

### Tier 4: Headless Browser E2E UI Suite
- **Puppeteer Browser Verification (`frontend/tests/headless_eval_bar.cjs`)**:
  - Launches headless Google Chrome (`puppeteer-core`).
  - Verifies evaluation bar visual behavior during Black checkmate sequences (Games 1, 2, 6, 8):
    - Bar does NOT flip to White advantage when Black has forced checkmate.
    - Zero height jitter across plies.
    - Damped cubic-bezier CSS transition (`300ms cubic-bezier(0.4, 0, 0.2, 1)`).
    - Optimistic continuity: Bar does not reset to 50% / 0.0 when moves are scrubbed.
  - Verifies CoachPanel move explanation cards, badges, and accuracy summaries.

---

## 3. The 11 Ground Truth Benchmark Games

| Game ID | Matchup | White Elo | Black Elo | Critical Move Assertions | Accuracy & Rating Thresholds |
|---|---|---|---|---|---|
| `game_1` | sam122336 vs PriyankShaw8 | 863 | 856 | Ply 28 (14... Nxd4): **BRILLIANT**<br>Ply 30 (15... Nc2#): **GREAT** | Black mate sequence; eval bar must not oscillate. |
| `game_2` | evilgg111 vs PriyankShaw8 | 928 | 904 | Multi-ply Black mating attack | Eval bar remains in Black territory throughout mate sequence. |
| `game_3` | PriyankShaw8 vs PLING_123 | 759 | 764 | Ply 36 (18... Kh8): **FORCED**<br>Ply 47 (24. Kd2): **FORCED**<br>Ply 51 (26. Rxh7#): **GREAT** | Intermediate club game; forced escape classification verified. |
| `game_4` | MagnusCarlsen vs ChristopherYoo | 3398 | 3210 | **0 Brilliant moves** (White)<br>No spam on Nd6+, Qd3, Kd1, Qxb7 | White accuracy >= 98.0%<br>Black accuracy 80.0%–83.5%<br>White performance rating >= 3200 |
| `game_5` | MagnusCarlsen vs ChristopherYoo | 3396 | 3226 | Master draw; tactical parity | Both players accuracy >= 92.0%<br>Both ratings >= 3200 |
| `game_6` | Symp21 vs BiratShaw8 | 500 | 480 | Ply 14 (7... / 8... Rxf7): **NOT BRILLIANT** (recapture)<br>Ply 38 (19... Bf5): **BRILLIANT** | Accuracy 50.0%–70.0%<br>Performance rating 100–600 |
| `game_7` | BiratShaw8 vs Samai-C | 401 | 370 | Ply 12 (6... Bxc3+): **NOT BRILLIANT** (routine trade) | Accuracy 50.0%–68.0% (down from 91.5%)<br>Performance rating 350–600 (down from 2270) |
| `game_8` | BiratShaw8 vs PriyankShaw8 | 517 | 848 | Ply 24 (12... Nxg4): **BRILLIANT**<br>Ply 48 (24... Ke8): **NOT BRILLIANT** (king retreat) | Tactical checkmate sequence; eval bar stability. |
| `game_9` | Bryanl106 vs Hikaru | 3015 | 3332 | High-accuracy GM win | Black accuracy >= 93.0%–97.5%<br>Black performance rating >= 3400 |
| `game_10` | artooon vs Hikaru | 3147 | 3343 | High-accuracy GM win | Black accuracy >= 93.0%–97.5%<br>Black performance rating >= 3400 |
| `game_11` | dk_1724 vs PriyankShaw8 | 873 | 848 | Ply 16 (8... Rxf7): **NOT BRILLIANT** (recapture) | Recapture of bishop on f7 excluded from sacrifice. |

---

## 4. Test Suite Execution Guide

### Running Tier 3: 11-Game Benchmark CLI

```powershell
# Run full benchmark across all 11 games (default depth 14)
python tools/benchmark_11_games.py

# Run quick benchmark with reduced depth for fast smoke-testing
python tools/benchmark_11_games.py --fast

# Run benchmark on a single game
python tools/benchmark_11_games.py --game game_4

# Run with custom depth and verbose move-by-move output
python tools/benchmark_11_games.py --game game_1 --depth 16 --verbose
```

### Running Tier 4: Headless Browser E2E Test

Prerequisites:
- Backend running on `http://127.0.0.1:8000`
- Frontend running on `http://localhost:5173` (or served from backend dist)

```powershell
# Run Puppeteer headless eval bar test
node frontend/tests/headless_eval_bar.cjs
```

---

## 5. Quality Acceptance Thresholds

A build or pull request is certified as **TEST_READY** only when all following criteria pass:

1. **Zero Brilliant Spam**:
   - `game_4` (Carlsen): exactly 0 Brilliant moves for White.
   - `game_6` 7... Rxf7 is NOT Brilliant.
   - `game_8` 48... Ke8 is NOT Brilliant.
   - `game_7` 6... Bxc3+ is NOT Brilliant.
   - `game_11` 8... Rxf7 is NOT Brilliant.
2. **True Brilliants Preserved**:
   - `game_1` 14... Nxd4 is classified as `BRILLIANT`.
   - `game_6` 19... Bf5 is classified as `BRILLIANT`.
   - `game_8` 12... Nxg4 is classified as `BRILLIANT`.
3. **Calibration Bounds**:
   - Carlsen Game 4: White accuracy $\ge 98.0\%$, White performance rating $\ge 3200$.
   - Hikaru Games 9 & 10: Black accuracy $\ge 93.0\%$, Black performance rating $\ge 3400$.
   - Beginner Games 6 & 7: Accuracy $50.0\%–70.0\%$, performance rating $100–600$.
4. **Ground-Truth Agreement**:
   - Overall move classification agreement $\ge 80.0\%$ with Chess.com ground truth across all 11 games.
5. **Evaluation Bar Stability**:
   - Checkmate sequences in Games 1, 2, 6, 8 maintain `white_mate <= 0` and bar height in Black territory without oscillating to White.
   - 0 layout jitter or flashes to 50% during continuous move playback.
