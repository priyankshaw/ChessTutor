#!/usr/bin/env python3
"""
ChessTutor 11-Game Benchmark & Ground Truth Parity Runner
========================================================

Executes automated regression testing across all 11 ground truth test games,
verifying:
  1. Zero Brilliant spam (Game 4 Carlsen = 0, Game 6/11 Rxf7 != Brilliant, Game 8 Ke8 != Brilliant, Game 7 Bxc3+ != Brilliant).
  2. True Brilliants preserved (Game 1 14... Nxd4!!, Game 6 19... Bf5!!, Game 8 12... Nxg4!!).
  3. Accuracy & Rating thresholds (Carlsen Game 4 >= 98% / >= 3200; Hikaru Games 9-10 >= 93% / >= 3400; Beginner Games 6-7 50-70% / 100-600).
  4. Evaluation bar checkmate perspective stability (Games 1, 2, 6, 8 maintain non-oscillating white_mate).
  5. Overall move classification agreement >= 80% with ground truth.

Usage:
    python -m tools.benchmark_11_games [--game GAME_ID] [--depth DEPTH] [--fast] [--verbose] [--strict]
"""

import sys
import os
import argparse
import asyncio
import json
import logging
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional, Tuple

# Ensure repository root is on sys.path
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from backend.engine.evaluator import StockfishEvaluator
from backend.services.analyzer import GameAnalyzer
from backend.engine.classifier import MoveClassification

logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
logger = logging.getLogger("benchmark")


@dataclass
class CheckResult:
    name: str
    passed: bool
    expected: str
    actual: str
    category: str  # "brilliant_spam", "true_brilliant", "accuracy", "rating", "key_move", "eval_bar"


@dataclass
class GameBenchmarkReport:
    game_id: str
    name: str
    white_username: str
    black_username: str
    white_acc: float
    black_acc: float
    white_perf: int
    black_perf: int
    white_brilliants: int
    black_brilliants: int
    checks: List[CheckResult] = field(default_factory=list)
    agreement_score: float = 0.0
    passed: bool = True

    def add_check(self, name: str, passed: bool, expected: str, actual: str, category: str):
        self.checks.append(CheckResult(name=name, passed=passed, expected=expected, actual=actual, category=category))
        if not passed:
            self.passed = False


class BenchmarkRunner:
    def __init__(self, dataset_path: str = "backend/tests/data/benchmark_games.json", depth: int = 14, verbose: bool = False):
        self.dataset_path = dataset_path
        self.depth = depth
        self.verbose = verbose
        self.evaluator: Optional[StockfishEvaluator] = None
        self.analyzer: Optional[GameAnalyzer] = None

    def load_dataset(self) -> List[Dict[str, Any]]:
        full_path = os.path.join(REPO_ROOT, self.dataset_path) if not os.path.isabs(self.dataset_path) else self.dataset_path
        if not os.path.exists(full_path):
            raise FileNotFoundError(f"Dataset file not found: {full_path}")
        with open(full_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def init_engine(self):
        if not self.evaluator:
            self.evaluator = StockfishEvaluator()
            self.analyzer = GameAnalyzer(self.evaluator)

    def close_engine(self):
        if self.evaluator:
            try:
                self.evaluator.close()
            except Exception:
                pass
            self.evaluator = None
            self.analyzer = None

    async def run_game(self, game_data: Dict[str, Any]) -> GameBenchmarkReport:
        gid = game_data["game_id"]
        name = game_data.get("name", gid)
        white_u = game_data.get("white", {}).get("username", "White")
        black_u = game_data.get("black", {}).get("username", "Black")
        assertions = game_data.get("assertions", {})
        pgn = game_data["pgn"]

        if self.verbose:
            print(f"\nAnalyzing {gid} ({name}) at depth {self.depth}...")

        res = await self.analyzer.analyze_game(pgn, depth=self.depth, use_ai=False)

        acc = res.get("accuracy", {})
        white_acc = float(acc.get("white", 0.0))
        black_acc = float(acc.get("black", 0.0))
        white_perf = int(acc.get("white_performance", 0))
        black_perf = int(acc.get("black_performance", 0))

        counts = res.get("counts", {})
        white_counts = counts.get("white", {})
        black_counts = counts.get("black", {})
        white_brilliants = int(white_counts.get(MoveClassification.BRILLIANT, white_counts.get("brilliant", 0)))
        black_brilliants = int(black_counts.get(MoveClassification.BRILLIANT, black_counts.get("brilliant", 0)))

        positions = res.get("positions", [])
        positions_by_ply = {p["ply"]: p for p in positions}

        report = GameBenchmarkReport(
            game_id=gid,
            name=name,
            white_username=white_u,
            black_username=black_u,
            white_acc=white_acc,
            black_acc=black_acc,
            white_perf=white_perf,
            black_perf=black_perf,
            white_brilliants=white_brilliants,
            black_brilliants=black_brilliants,
        )

        # 1. Zero Brilliant Spam Checks
        if assertions.get("zero_brilliant_spam"):
            report.add_check(
                name="Zero White Brilliant Moves",
                passed=(white_brilliants == 0),
                expected="0 brilliants",
                actual=f"{white_brilliants} brilliants",
                category="brilliant_spam"
            )

        max_b = assertions.get("max_brilliants")
        if max_b:
            if "white" in max_b:
                report.add_check(
                    name=f"Max White Brilliants (<= {max_b['white']})",
                    passed=(white_brilliants <= max_b["white"]),
                    expected=f"<= {max_b['white']}",
                    actual=str(white_brilliants),
                    category="brilliant_spam"
                )
            if "black" in max_b:
                report.add_check(
                    name=f"Max Black Brilliants (<= {max_b['black']})",
                    passed=(black_brilliants <= max_b["black"]),
                    expected=f"<= {max_b['black']}",
                    actual=str(black_brilliants),
                    category="brilliant_spam"
                )

        # 2. Key Moves (Preserved Brilliants, Non-Brilliants, Forced, Great)
        key_moves = assertions.get("key_moves", [])
        for km in key_moves:
            ply = km["ply"]
            san = km["san"]
            expected_class = km.get("expected_classification")
            prohibited_classes = km.get("prohibited_classifications", [])

            pos = positions_by_ply.get(ply)
            if not pos:
                report.add_check(
                    name=f"Ply {ply} ({san}) presence",
                    passed=False,
                    expected=f"Ply {ply} exists",
                    actual="Missing",
                    category="key_move"
                )
                continue

            actual_class = pos["classification"]["classification"].upper()

            if expected_class:
                is_brilliant_check = (expected_class.upper() == "BRILLIANT")
                cat = "true_brilliant" if is_brilliant_check else "key_move"
                report.add_check(
                    name=f"Ply {ply} ({san}) classification",
                    passed=(actual_class == expected_class.upper()),
                    expected=expected_class.upper(),
                    actual=actual_class,
                    category=cat
                )

            for prohibited in prohibited_classes:
                is_spam_check = (prohibited.upper() == "BRILLIANT")
                cat = "brilliant_spam" if is_spam_check else "key_move"
                report.add_check(
                    name=f"Ply {ply} ({san}) not {prohibited.upper()}",
                    passed=(actual_class != prohibited.upper()),
                    expected=f"!= {prohibited.upper()}",
                    actual=actual_class,
                    category=cat
                )

        # 3. Accuracy Thresholds
        if "white_accuracy_min" in assertions:
            min_val = assertions["white_accuracy_min"]
            report.add_check(
                name=f"White Accuracy >= {min_val}%",
                passed=(white_acc >= min_val),
                expected=f">= {min_val}%",
                actual=f"{white_acc}%",
                category="accuracy"
            )

        if "white_accuracy_range" in assertions:
            r_min, r_max = assertions["white_accuracy_range"]
            report.add_check(
                name=f"White Accuracy in [{r_min}%, {r_max}%]",
                passed=(r_min <= white_acc <= r_max),
                expected=f"[{r_min}%, {r_max}%]",
                actual=f"{white_acc}%",
                category="accuracy"
            )

        if "black_accuracy_min" in assertions:
            min_val = assertions["black_accuracy_min"]
            report.add_check(
                name=f"Black Accuracy >= {min_val}%",
                passed=(black_acc >= min_val),
                expected=f">= {min_val}%",
                actual=f"{black_acc}%",
                category="accuracy"
            )

        if "black_accuracy_range" in assertions:
            r_min, r_max = assertions["black_accuracy_range"]
            report.add_check(
                name=f"Black Accuracy in [{r_min}%, {r_max}%]",
                passed=(r_min <= black_acc <= r_max),
                expected=f"[{r_min}%, {r_max}%]",
                actual=f"{black_acc}%",
                category="accuracy"
            )

        # 4. Performance Rating Thresholds
        if "white_rating_min" in assertions:
            min_r = assertions["white_rating_min"]
            report.add_check(
                name=f"White Performance Rating >= {min_r}",
                passed=(white_perf >= min_r),
                expected=f">= {min_r}",
                actual=str(white_perf),
                category="rating"
            )

        if "white_rating_range" in assertions:
            r_min, r_max = assertions["white_rating_range"]
            report.add_check(
                name=f"White Rating in [{r_min}, {r_max}]",
                passed=(r_min <= white_perf <= r_max),
                expected=f"[{r_min}, {r_max}]",
                actual=str(white_perf),
                category="rating"
            )

        if "black_rating_min" in assertions:
            min_r = assertions["black_rating_min"]
            report.add_check(
                name=f"Black Performance Rating >= {min_r}",
                passed=(black_perf >= min_r),
                expected=f">= {min_r}",
                actual=str(black_perf),
                category="rating"
            )

        if "black_rating_range" in assertions:
            r_min, r_max = assertions["black_rating_range"]
            report.add_check(
                name=f"Black Rating in [{r_min}, {r_max}]",
                passed=(r_min <= black_perf <= r_max),
                expected=f"[{r_min}, {r_max}]",
                actual=str(black_perf),
                category="rating"
            )

        # 5. Checkmate Perspective Stability
        if assertions.get("checkmate_perspective_stable"):
            mate_flips = 0
            for p in positions:
                white_mate = p.get("eval", {}).get("white_mate")
                white_win_pct = p.get("eval", {}).get("white_win_percent", 50.0)
                # Check for perspective flip: if Black has forced mate, white_mate must not be positive (> 0)
                # and white_win_pct must not indicate White winning (e.g. > 60%)
                if p["color"] == "black" and p.get("eval", {}).get("mate") is not None:
                    raw_mate = p["eval"]["mate"]
                    if raw_mate > 0:  # Black is mating
                        if white_mate is not None and white_mate > 0:
                            mate_flips += 1
                        if white_win_pct > 50.0:
                            mate_flips += 1
            report.add_check(
                name="Checkmate Perspective Invariant (white_mate <= 0 on Black mate)",
                passed=(mate_flips == 0),
                expected="0 perspective flips",
                actual=f"{mate_flips} flips",
                category="eval_bar"
            )

        # 6. Move Agreement Score
        total_checks = len(report.checks)
        passed_checks = sum(1 for c in report.checks if c.passed)
        report.agreement_score = round((passed_checks / total_checks * 100.0), 1) if total_checks > 0 else 100.0

        if self.verbose:
            self._print_game_details(report, positions)

        return report

    def _print_game_details(self, report: GameBenchmarkReport, positions: List[Dict[str, Any]]):
        print(f"\n--- {report.game_id}: {report.name} ---")
        print(f"White: {report.white_username} | Acc: {report.white_acc}% | Perf: {report.white_perf} | Brilliants: {report.white_brilliants}")
        print(f"Black: {report.black_username} | Acc: {report.black_acc}% | Perf: {report.black_perf} | Brilliants: {report.black_brilliants}")
        print("Checks:")
        for c in report.checks:
            status = "PASS" if c.passed else "FAIL"
            print(f"  [{status}] {c.name}: expected {c.expected}, got {c.actual}")

    async def run_all(self, game_id_filter: Optional[str] = None) -> Tuple[List[GameBenchmarkReport], bool]:
        games = self.load_dataset()
        if game_id_filter:
            games = [g for g in games if g["game_id"] == game_id_filter]
            if not games:
                print(f"Error: Game '{game_id_filter}' not found in dataset.")
                return [], False

        self.init_engine()
        reports = []
        all_passed = True

        try:
            for g in games:
                rep = await self.run_game(g)
                reports.append(rep)
                if not rep.passed:
                    all_passed = False
        finally:
            self.close_engine()

        return reports, all_passed


def print_summary_scorecard(reports: List[GameBenchmarkReport]):
    print("\n" + "=" * 90)
    print("                      CHESSTUTOR 11-GAME BENCHMARK SCORECARD")
    print("=" * 90)
    header = f"{'Game ID':<9} | {'Matchup':<28} | {'W Acc (Perf)':<15} | {'B Acc (Perf)':<15} | {'Brill (W/B)':<11} | {'Status':<6}"
    print(header)
    print("-" * 90)

    for r in reports:
        matchup = f"{r.white_username[:12]} vs {r.black_username[:12]}"
        w_acc_perf = f"{r.white_acc:5.1f}% ({r.white_perf})"
        b_acc_perf = f"{r.black_acc:5.1f}% ({r.black_perf})"
        brill = f"{r.white_brilliants} / {r.black_brilliants}"
        status = "PASS" if r.passed else "FAIL"
        print(f"{r.game_id:<9} | {matchup:<28} | {w_acc_perf:<15} | {b_acc_perf:<15} | {brill:<11} | {status:<6}")

    print("-" * 90)

    # Category Breakdown
    cat_counts: Dict[str, List[int]] = {}
    for r in reports:
        for c in r.checks:
            if c.category not in cat_counts:
                cat_counts[c.category] = [0, 0]  # [passed, total]
            cat_counts[c.category][1] += 1
            if c.passed:
                cat_counts[c.category][0] += 1

    print("\nBenchmark Assertions by Category:")
    cat_labels = {
        "brilliant_spam": "Zero Brilliant Spam",
        "true_brilliant": "True Brilliants Preserved",
        "accuracy": "Accuracy Calibration",
        "rating": "Performance Rating Calibration",
        "key_move": "Key Move Classifications",
        "eval_bar": "Evaluation Bar Checkmate Stability"
    }

    all_total_passed = 0
    all_total_checks = 0
    for cat, (p, t) in cat_counts.items():
        all_total_passed += p
        all_total_checks += t
        pct = (p / t * 100.0) if t > 0 else 0.0
        label = cat_labels.get(cat, cat)
        print(f"  • {label:<35}: {p:2d}/{t:2d} passed ({pct:5.1f}%)")

    overall_agreement = (all_total_passed / all_total_checks * 100.0) if all_total_checks > 0 else 0.0
    print(f"\nOverall Ground Truth Agreement: {overall_agreement:.1f}% (Threshold: >= 80.0%)")
    print("=" * 90)


def main():
    parser = argparse.ArgumentParser(description="Run ChessTutor 11-Game Ground Truth Benchmark")
    parser.add_argument("--game", type=str, default=None, help="Run single game by ID (e.g. game_1, game_4)")
    parser.add_argument("--depth", type=int, default=14, help="Stockfish evaluation depth (default: 14)")
    parser.add_argument("--fast", action="store_true", help="Fast smoke mode (depth=10)")
    parser.add_argument("--verbose", action="store_true", help="Print move-by-move evaluation and check details")
    parser.add_argument("--strict", action="store_true", help="Exit with non-zero code on any assertion failure")
    parser.add_argument("--dataset", type=str, default="backend/tests/data/benchmark_games.json", help="Path to the benchmark game dataset")
    args = parser.parse_args()

    depth = 10 if args.fast else args.depth

    runner = BenchmarkRunner(dataset_path=args.dataset, depth=depth, verbose=args.verbose)
    reports, all_passed = asyncio.run(runner.run_all(game_id_filter=args.game))

    if not reports:
        sys.exit(1)

    print_summary_scorecard(reports)

    # Compute overall agreement
    total_passed = sum(sum(1 for c in r.checks if c.passed) for r in reports)
    total_checks = sum(len(r.checks) for r in reports)
    overall_agreement = (total_passed / total_checks * 100.0) if total_checks > 0 else 0.0

    if args.strict and (not all_passed or overall_agreement < 80.0):
        print("\nBenchmark Status: FAILED (strict mode enforced)")
        sys.exit(1)
    elif not all_passed:
        print("\nBenchmark Status: COMPLETED with failures (see categories above)")
        sys.exit(1 if args.strict else 0)
    else:
        print("\nBenchmark Status: PASSED (All criteria satisfied!)")
        sys.exit(0)


if __name__ == "__main__":
    main()
