# Project: ChessTutor Calibration & Ground Truth Parity

## Architecture
ChessTutor is an intelligent chess analysis and tutoring platform featuring Stockfish 19 NNUE position evaluation, CAPS2 accuracy scoring, tactical motif detection, move classification, and interactive game review.

```
                      [ Chess.com API / User PGN ]
                                   │
                                   ▼
                      [ backend/services/game_fetcher.py ]
                                   │
                                   ▼
                      [ backend/services/analyzer.py ]
                         │                   │
      ┌──────────────────┴─────────────┐     │
      ▼                                ▼     ▼
[ evaluator.py ]              [ tactics.py ] [ explainer.py ]
 (Stockfish NNUE)              (Sacrifices,   (Refutations,
                                PV Follow-up)  Motifs)
      │                                │     │
      └──────────────────┬─────────────┘     │
                         ▼                   │
                  [ classifier.py ] ◄────────┘
                   - Move Classifications (R1, Forced, Great)
                   - CAPS2 Accuracy Scoring
                   - Performance Rating (R4: 350-3500 Elo)
                         │
                         ▼
             [ JSON Response with white_mate ]
                         │
            ┌────────────┴────────────┐
            ▼                         ▼
   [ EvaluationBar.jsx ]     [ CoachPanel.jsx & AccuracySummary.jsx ]
   - Anti-volatility         - 11-Tier Move Badges
   - Consistent perspective  - CAPS2 Dials & Performance Badges
   - Optimistic continuity   - Verified Tactical Refutations
```

---

## Code Layout & Write Boundaries

To guarantee zero race conditions between concurrent subagents:
- **E2E Testing Track Orchestrator / Workers**:
  - Exclusively owns: `scratch/test_games.json`, `scratch/benchmark_11_games.py`, `frontend/tests/headless_eval_bar.cjs`, `TEST_INFRA.md`, `TEST_READY.md`
- **Implementation Track — Milestone 1 (M1: Tactics & Brilliant Validation)**:
  - Exclusively owns: `backend/engine/tactics.py`
- **Implementation Track — Milestone 2 (M2: Eval Bar & Perspective Consistency)**:
  - Exclusively owns: `backend/services/analyzer.py`, `backend/main.py`, `frontend/src/components/EvaluationBar.jsx`, `frontend/src/components/EvaluationGraph.jsx`
- **Implementation Track — Milestone 3 (M3: Rating Calibration & Refutations)**:
  - Exclusively owns: `backend/engine/classifier.py`, `backend/engine/explainer.py`
- **Final Milestone (M_FINAL: Full Parity & Acceptance Verification)**:
  - Validates and tunes across modules if needed to ensure 100% pass on `scratch/benchmark_11_games.py` and `headless_eval_bar.cjs`.

---

## Feature Inventory

Every feature identified in the Survey phase mapped to its assigned milestone:

| # | Feature | Description | Milestone | Source |
|---|---------|-------------|-----------|--------|
| 1 | Strict Brilliant Sacrifice Detection | Active & passive sacrifice detection requiring piece to be newly en prise / unshielded; excludes king moves, evasions, and recaptures. | M1 | R1, survey_1 |
| 2 | Tactical Follow-up & PV Verification | Verifies sacrifice leads to forced mate or material regained / decisive advantage (>= +3.0) in Stockfish PV. | M1 | R1, survey_1 |
| 3 | Brilliant Move Eligibility | Restricts Brilliant to exact #1 moves (or decisive mating trap sacrifices) passing follow-up verification. | M1 | R1, survey_1 |
| 4 | Accurate Recapture Detection | Fix `is_recapture` so it only flags captures of pieces that actually captured on previous move. | M1 | R1, survey_1 |
| 5 | Consistent `white_mate` in Analyzer | Normalize `white_mate = eval_mate if color == "white" else -eval_mate` (and 0 on mate) in `analyzer.py` and `main.py`. | M2 | R2, survey_2 |
| 6 | Anti-Volatility Evaluation Bar | `EvaluationBar.jsx` renders `white_mate` consistently without alternating 180° on Black mating sequences. | M2 | R2, survey_2 |
| 7 | Optimistic Continuity & Damped Transition | `EvaluationBar.jsx` uses `lastEvalRef` to eliminate flashes to 50%/0.0, with cubic-bezier transition. | M2 | R2, survey_2 |
| 8 | Anti-Sawtooth Evaluation Graph | `EvaluationGraph.jsx` renders `white_mate` and `white_cp` to prevent +8/-8 sawtooth lines. | M2 | R2, survey_2 |
| 9 | Context-Aware Performance Rating | Incorporate player & opponent Elo from PGN headers into logistic expected accuracy model (350-3500 Elo). | M3 | R4, survey_3 |
| 10 | Calibrated Accuracy in Won Positions | Blunder/mistake evaluated before win-margin in saturated zones to prevent beginner 90%+ inflation. | M3 | R4, survey_3 |
| 11 | Ground-Truth Tactical Refutations | Ground coach explanations on `opp_top_move` / `pv_san` to eliminate hallucinated hanging piece / fork claims. | M3 | R3, survey_3 |
| 12 | 11 Ground Truth Test Games Dataset | `scratch/test_games.json` storing all 11 games with verified PGNs, player Elos, and move annotations. | E2E_TRACK | Acceptance Criteria, survey_3 |
| 13 | Automated 11-Game Benchmark CLI | `scratch/benchmark_11_games.py` asserting 0 brilliant spam, true brilliants, rating/accuracy bands, >= 80% parity. | E2E_TRACK | Acceptance Criteria, survey_3 |
| 14 | Headless Browser Verification Suite | `frontend/tests/headless_eval_bar.cjs` with Puppeteer verifying bar stability, no mate oscillation, and UI dials. | E2E_TRACK | Acceptance Criteria, survey_2 |

---

## Milestones

| # | Name | Scope | Dependencies | Status |
|---|------|-------|-------------|--------|
| **E2E** | E2E Testing Suite & Infrastructure | Create `scratch/test_games.json`, `scratch/benchmark_11_games.py`, `frontend/tests/headless_eval_bar.cjs`, and publish `TEST_READY.md`. | none | PLANNED |
| **M1** | Tactics Engine & Brilliant Validation | Implement `backend/engine/tactics.py` fixes: `detect_sacrifice`, `is_recapture`, `verify_tactical_followup`. | none | PLANNED |
| **M2** | Evaluation Bar & Perspective Consistency | Implement `white_mate` in `backend/services/analyzer.py`, `backend/main.py`, update `EvaluationBar.jsx` and `EvaluationGraph.jsx`. | none | PLANNED |
| **M3** | Contextual Rating & Ground-Truth Explainer | Overhaul `backend/engine/classifier.py` (`estimate_performance_rating`, `calculate_move_accuracy`) and `backend/engine/explainer.py`. | M1 | PLANNED |
| **M_FINAL** | Final E2E Regression & Parity Verification | Execute 100% pass on `scratch/benchmark_11_games.py` (Tiers 1-4) and live Puppeteer browser suite, followed by Tier 5 adversarial tests. | E2E, M1, M2, M3 | PLANNED |

---

## Interface Contracts

### 1. `backend/engine/tactics.py`
```python
def is_recapture(before_board: chess.Board, move: chess.Move) -> bool:
    """Returns True iff move captures the piece that just captured on opponent's previous move."""

def detect_sacrifice(
    before_board: chess.Board,
    after_board: chess.Board,
    move: chess.Move
) -> Optional[Dict[str, Any]]:
    """Detects active or passive piece sacrifice.
    Excludes king moves, in-check evasions, and routine trades.
    For passive sacrifices, requires the piece to be newly attacked on prev_move or unshielded by current move.
    """

def verify_tactical_followup(
    board_after: chess.Board,
    played_color: chess.Color,
    sacrifice: Dict[str, Any],
    top_move_eval: Dict[str, Any]
) -> bool:
    """Verifies that the sacrifice leads to:
    1. Forced checkmate in PV or opponent acceptance refutation, OR
    2. Material regained / major piece won within 3-5 ply continuation, OR
    3. Maintenance of overwhelming decisive advantage (>= +3.0 pawns) with sound initiative.
    """
```

### 2. `backend/services/analyzer.py` & `backend/main.py`
In every position's `eval` dict:
```python
"eval": {
    "cp": played_cp,
    "mate": eval_before.get("eval_mate"),
    "white_mate": white_mate,          # integer: positive for White mate, negative for Black mate, 0 on delivered checkmate
    "white_cp": white_cp,              # integer: positive for White cp, negative for Black cp
    "win_percent": played_win_pct,
    "best_win_percent": best_win_pct,
    "white_win_percent": white_win_percent  # float: clamped 3.0 to 97.0
}
```

### 3. `backend/engine/classifier.py`
```python
def estimate_performance_rating(
    accuracy: float,
    is_winner: bool = False,
    player_rating: Optional[int] = None,
    opponent_rating: Optional[int] = None
) -> int:
    """Estimates performance rating (350-3500+ Elo) based on contextual opponent rating or calibrated human spline."""

def calculate_move_accuracy(
    win_loss: float,
    cp_loss: int,
    classification: str,
    eval_before_cp: Optional[int] = None
) -> float:
    """Calculates non-saturating CAPS2 move accuracy, factoring centipawn loss in saturated positions."""
```

### 4. `backend/engine/explainer.py`
```python
def explain_move(
    board_before: chess.Board,
    board_after: chess.Board,
    played_move: chess.Move,
    best_move: chess.Move,
    classification: str,
    eval_before: Dict[str, Any],
    eval_after: Dict[str, Any]
) -> Dict[str, Any]:
    """Generates ground-truth Chess.com style feedback verified against opp_top_move and pv_san."""
```
