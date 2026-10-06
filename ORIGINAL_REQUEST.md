# Original User Request

## 2026-09-29T12:47:27Z

# Teamwork Project Prompt — Calibration & Game Review Parity

Calibrate ChessTutor's game review engine, CAPS2 accuracy calculation, move classifications, evaluation bar, and coach feedback to achieve near-identical parity with Chess.com Game Review across all rating tiers (from 400 beginner to 2800+ master).

Working directory: d:/Applications/ChessTutor
Integrity mode: development

## 1. Problem Statement & Root Cause Analysis

Empirical testing on real Chess.com games—including a 400-elo match (BiratShaw8 401 vs Samai-C 370) and three 800–1000 elo matches (PriyankShaw8)—revealed critical failure modes in the current engine:

1. Massively Inflated Accuracy & Rating in Won Positions:
   - A 400-elo beginner game received 91.5% accuracy and a ~2270 Grandmaster performance rating!
   - Root Cause: Win-loss sigmoid saturation. Once Black was up a piece (+3.0 to +8.0), both best_win_pct and played_win_pct saturated at ~100.0%. Consequently, win_loss = 0.0, granting 100% accuracy on every move regardless of how sloppy or inaccurate it was.
2. Every Move Marked as "Best Move":
   - Over 22 consecutive moves in the 400-elo game were labeled ★ Best Move, with 0 Excellent and 0 Good.
   - Root Cause: classify_move contained `if is_top_move or win_loss <= 0.8: return BEST`. Because win_loss saturated at 0.0, every non-blundering move in a won position was classified as Best Move, even if it was the 5th best move.
3. Routine Exchanges Classified as "Brilliant":
   - 6... Bxc3+ (trading a bishop for a knight) was awarded Brilliant Move (!!).
   - Root Cause: detect_sacrifice used static piece values (Bishop: 330, Knight: 320). When Bishop took Knight, 330 > 320 produced net_loss = 10, which falsely triggered a "piece sacrifice" on a standard exchange.
4. Missing "Forced" Classification:
   - Moves where only 1 legal response exists (e.g. king escaping check) were incorrectly labeled Best Move.
5. Missing "Great Move" Single-Solution Recognition:
   - Moves delivering checkmate (15... Nc2#, 26. Rxh7#) or moves that were the only winning solution (gap to 2nd move >= 150 cp) were labeled standard Best instead of Great (!).

---

## Requirements

### R1. Strict "Best Move" Eligibility & Ranking Hierarchy
- A move can ONLY be classified as ★ Best Move if `played_move.uci() == best_move_uci` (the engine's actual #1 choice).
- If the played move is NOT the #1 move:
  - If it is runner-up with minimal loss, classify as Excellent (✓).
  - If it maintains the position with moderate loss, classify as Good (✓).
  - If it drops significant eval (>= 40 cp or >= 4% win prob), classify as Inaccuracy (?!), even if the position remains technically won.
  - Never award "Best Move" to a suboptimal move due to sigmoid saturation.

### R2. Genuine Material Sacrifice Threshold for "Brilliant" (!!)
- A move may only be classified as Brilliant if there is a genuine material sacrifice:
  - Minor piece sacrifice: Net material loss >= 180 cp (minor piece for pawn or nothing).
  - Exchange sacrifice: Net material loss >= 150 cp (rook for minor piece or pawn).
  - Queen sacrifice: Net material loss >= 350 cp.
  - Hanging piece sacrifice: Leaving another major/minor piece en prise for a decisive mating net or tactical refutation (e.g. leaving Rook on h8 to mate on c2).
- Routine equal-value trades (Bishop for Knight, Bishop for Bishop, Rook for Rook, Queen for Queen) must never be classified as sacrifices.
- The sacrifice must be the engine's top choice and result in a winning or sound position.

### R3. Calibrated Non-Saturating CAPS2 Accuracy & Performance Rating
- Revise calculate_move_accuracy to account for both win-probability loss and centipawn loss when evaluations are in the saturated zone (>= +3.0 or <= -3.0):
  - In saturated positions, scale accuracy by centipawn drop (e.g. dropping from +8.0 to +4.0 loses substantial accuracy, typically scoring 65%–75% for that move, not 100%).
- Ensure a typical 400-elo game scores between 45% and 65% accuracy, with performance ratings calibrated to 350–650, matching Chess.com.
- Ensure master-level play scores 85%–98% accuracy.

### R4. "Forced Move" Classification (➔ / Neutral Grey #6b7280)
- Detect when len(board_before.legal_moves) == 1.
- Assign MoveClassification.FORCED (➔).
- Forced moves must not inflate or deflate player accuracy scores.

### R5. "Great Move" (!) Single-Solution & Checkmate Criteria
- Award Great Move (!) when:
  1. The played move is the top engine move AND the difference between the 1st and 2nd best move is >= 150 cp or >= 12% win probability (the single winning or saving move).
  2. The move delivers checkmate (#) in a complex tactical sequence.

### R6. Chess.com-Identical Move Feedback & Coach Explanations
- The coach panel must provide structured Chess.com-style feedback:
  - Headline: e.g., "Brilliant move! You sacrificed the rook to set up an unstoppable mating net."
  - Move Played: Explaining why the move was good or flawed.
  - Engine Best: Highlighting the refutation or recommended alternative.
  - Continuation: Showing 3–5 moves of clean continuation.

### R7. Fluid, Non-Jittery Evaluation Bar
- Maintain optimistic continuity during move evaluation requests (never flash to 50% or 0.0).
- Damped CSS animation (transition: height 300ms cubic-bezier(0.4, 0, 0.2, 1)).

---

## Acceptance Criteria

### Automated Verification
- [ ] Run verification script on the 400-elo game (BiratShaw8 vs Samai-C):
  - Accuracy for both players drops from 91% to realistic 50%–68%.
  - Performance rating drops from ~2270 to realistic 400–700.
  - 6... Bxc3+ is classified as Best or Good, NOT Brilliant.
  - Plies 19–45 show a realistic distribution of Best, Excellent, Good, and Inaccuracy (not all Best).
- [ ] Run benchmark on the 3 PriyankShaw8 games:
  - Game 1 14... Nxd4 is classified as Brilliant (!!).
  - Game 1 15... Nc2# and Game 3 26. Rxh7# are classified as Great (!).
  - Game 3 18... Kh8 and 24. Kd2 are classified as Forced (➔).
  - Overall agreement with Chess.com ground truth across all games exceeds 80%.

### Browser & UI Verification
- [ ] Live UI at http://localhost:5173/ displays clean badges, non-jittery eval bar, and accurate coach explanations across all test games.

## 2026-09-30T14:58:10Z

# Teamwork Project Prompt — Calibration & Ground Truth Parity

> Status: Launched (delegated to teamwork_preview multi-agent system)
> Goal: Execute multi-agent calibration across 11 games → verify acceptance criteria
> Requested team: Full multi-agent team to parallelize engine calibration, tactical refutations, eval bar stabilization, and full 11-game browser testing.

Calibrate ChessTutor's game review engine, evaluation bar stability, brilliant move validation, CAPS2 accuracy scoring, and coach feedback to achieve near-identical parity with Chess.com across all 11 ground truth test games (spanning from 380 Elo beginner games to 3470 Elo Super Grandmaster matches).

Working directory: d:/Applications/ChessTutor
Integrity mode: development

## Problem Analysis & Findings from 11-Game Benchmark

Empirical testing on the 11 user games revealed three critical issues:
1. Brilliant Move Spam (No Future Material Gain or Checkmate):
   - In Game 4 (Magnus Carlsen vs. Christopher Yoo), 4 different normal moves (Nd6+, Qd3, Kd1, Qxb7) were falsely classified as Brilliant (!!).
   - In Game 6, a standard recapture 7... Rxf7 was classified as an exchange sacrifice and labeled Brilliant.
   - In Game 8, a king retreat 48... Ke8 was labeled Brilliant simply because a knight on f2 was attacked.
   - Root Causes:
     - detect_sacrifice in backend/engine/tactics.py checked if any piece on the board was unprotected, flagging moves as "hanging piece sacrifices" even when the piece had already been sitting on the board for moves and was not newly sacrificed.
     - is_brilliant_eligible in backend/engine/classifier.py included a condition played_win_pct >= 70.0 and win_loss <= 12.0, allowing suboptimal moves in won positions to claim Brilliant status.
     - Neither tactics.py nor classifier.py verified whether the sacrifice actually led to future material gain or forced checkmate in Stockfish's principal variation (PV).
2. Volatile Evaluation Bar (Checkmate Perspective Oscillation):
   - In backend/services/analyzer.py, eval.mate is relative to the side to move (positive if side to move is mating, negative if getting mated).
   - In frontend/src/components/EvaluationBar.jsx, mate > 0 was unconditionally rendered as White advantage.
   - Consequently, when Black delivered a forced checkmate sequence (e.g. Games 1, 2, 6, 8), the evaluation bar oscillated wildly between 98% White and 98% Black on alternating plies!
3. Player Rating Disconnection in High-Level and Beginner Games:
   - estimate_performance_rating used a flat accuracy curve without player or opponent Elo context.
   - Hikaru playing at 94%–96% against a 3000+ GM received a rating of ~1980–2620 (instead of 3600–3750 on Chess.com).
   - 400 Elo beginner games scored performance ratings of 800–1000 (instead of 100–400 on Chess.com).

---

## Requirements

### R1. Strict Brilliant Move (!!) Validation via Tactical Follow-up
- A move may ONLY be classified as Brilliant (!!) if:
  1. It is the engine's exact #1 move (is_exact_best == True and win_loss <= 0.8).
  2. It is not an opening book move, forced move, or recapture (is_recapture == False).
  3. A genuine material sacrifice occurs:
     - Active sacrifice: The moved piece lands on a legally capturable square with net material loss >= 150 cp.
     - Passive sacrifice: A valuable piece (>= 300 cp) that was threatened by the opponent's previous move or unshielded by the current move is deliberately left en prise.
  4. Strict Future Justification: The sacrifice MUST lead to a tangible, decisive advantage in the principal variation (PV):
     - Forced Checkmate: Stockfish PV indicates a forced mating sequence, OR
     - Material Regained / Decisive Advantage: Within the 3–5 ply continuation following opponent acceptance, the player regains equal or greater material, OR wins an opposing major piece, OR maintains an overwhelming eval (>= +3.0 pawns with decisive initiative).
  5. Casual trades, random hanging pieces in won positions, or sacrifices that do not win material back or mate must never be labeled Brilliant.

### R2. Anti-Volatility Evaluation Bar & Consistent Checkmate Perspective
- In backend/services/analyzer.py, compute and provide white_mate:
  - white_mate = eval_mate if color == "white" else -eval_mate.
- In frontend/src/components/EvaluationBar.jsx:
  - Base mate height and labels strictly on white_mate (positive = White mating, negative = Black mating).
  - Use white_win_percent directly when available, clamped smoothly between 3.0% and 97.0%.
  - Maintain optimistic continuity during move processing without resetting to 0.0 or 50%.
  - Apply cubic-bezier transition damping (transition: height 300ms cubic-bezier(0.4, 0, 0.2, 1)).

### R3. Ground Truth Feedback & Refutation Accuracy
- The coach panel must provide contextually accurate feedback directly derived from the engine's move tree:
  - If a move is a Blunder, Miss, or Mistake, clearly state the specific tactical refutation or missed tactic (e.g. "Overlooked fork on d4", "Allowed queen infiltration on g2").
  - Do not hallucinate false reasons (such as claiming a piece was won when no piece was won, or claiming a mate threat when none exists).
  - Provide clean 3–4 ply continuation lines that show the refutation clearly.

### R4. Context-Aware Performance Rating Calibration (350–3500 Elo)
- Incorporate player and opponent Elo from PGN headers into estimate_performance_rating:
  - High-tier matches (GM games >= 2700 Elo with accuracies >= 90%) scale to realistic 3000–3750 performance ratings matching Chess.com.
  - Low-tier matches (Beginner games <= 500 Elo with accuracies <= 65%) scale to realistic 100–450 performance ratings.
  - When PGN headers lack ratings, use calibrated fallback mapping anchored to human player data.

---

## Acceptance Criteria

### Automated Verification Against 11 Test Games
- [ ] Run automated regression benchmark (scratch/benchmark_11_games.py) on all 11 test games:
  - Zero Brilliant Spam: Game 4 has 0 Brilliant moves (down from 4). Game 6 7... Rxf7 is NOT Brilliant. Game 8 48... Ke8 is NOT Brilliant.
  - True Brilliants Preserved: Game 1 14... Nxd4, Game 6 19... Bf5, and Game 8 12... Nxg4 are correctly awarded Brilliant (!!).
  - Magnus Carlsen Game 4: White accuracy >= 98%, Black accuracy ~ 80% - 83%. White rating >= 3200.
  - Hikaru Games 9 & 10: Black accuracy >= 93% - 97%. Black rating >= 3400.
  - Beginner Games 6 & 7: Accuracy scores between 50% and 70%, performance ratings matching beginner bands (100 - 600).
  - Overall Move Classification Parity: >= 80% near-exact agreement with Chess.com ground truth across all 11 games.

### Live UI & Browser Verification
- [ ] Puppeteer headless browser test verifies:
  - Evaluation bar is stable with 0 jitter when playing moves interactively.
  - Checkmate sequences in Games 1, 2, 6, 8 do not cause the evaluation bar to oscillate between White and Black.
  - Move-by-move coach explanations match the tactical reality on the board.
  - Review dashboard displays accurate CAPS2 dials and performance rating badges.
