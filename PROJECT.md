# ChessTutor architecture

**Creator and maintainer: Priyank Shaw**

ChessTutor combines a local FastAPI service, native Stockfish processes, and a React review interface. [README.md](README.md) covers setup and use.

## Analysis flow

1. The frontend accepts a PGN or a game fetched through an online profile importer.
2. `backend/services/analyzer.py` parses the game and replays its legal positions.
3. `backend/engine/evaluator.py` requests evaluations and principal variations from Stockfish.
4. `classifier.py` assigns move labels using evaluation changes and tactical context.
5. `explainer.py`, `move_evidence.py`, `teaching.py`, and `purpose.py` build explanations from board changes and legal continuations.
6. The API returns positions, evaluations, classifications, explanations, and variation steps to the React interface.

## Backend responsibilities

| Module | Responsibility |
| --- | --- |
| `backend/main.py` | API routes, request validation, and serving an existing frontend build. |
| `engine/stockfish_manager.py` | Locate the bundled engine or an engine on the system path; attempt a download when unavailable. |
| `engine/evaluator.py` | Game-review engine configuration and searches. |
| `engine/opponent.py` | Separate, serialized computer-opponent searches and legal game replay. |
| `engine/classifier.py` | Move classifications, accuracy estimates, and performance estimates. |
| `engine/move_evidence.py` | Attacks, defenders, discovered attacks, forks, and legal line explanations. |
| `engine/teaching.py` | Compare the played move with the alternative using verified consequences. |
| `engine/purpose.py` | Complete explanations and legal illustrations of preventive plans. |
| `services/game_fetcher.py` | Fetch public Chess.com and Lichess games. |
| `services/opening_explorer.py` | Opening explorer requests. |

## Frontend responsibilities

`App.jsx` coordinates imported games, review positions, practice, variations, settings, and the active workspace. Components render the board, evaluations, review summaries, coach, imports, and computer play.

`useResponsiveBoard.js` controls board sizing. `useWorkspaceNavigation.js` coordinates application and browser navigation. The Coach has a fixed height with internal scrolling to keep move controls stable.

`utils/explanationText.js` renders moves in words and identifies White or Black explicitly. `utils/pgn.js` and `PgnActions.jsx` preserve the full game and export explored branches separately.

## Explanation principles

- Explain the selected move's consequence before discussing an opponent reply.
- Identify the relevant square, piece, defender, or material change.
- Compare alternatives from the position before the selected move.
- Separate recorded game moves from hypothetical analysis continuations.
- Replay illustrative lines legally and label possibilities without assuming they are forced.
- Preserve the engine-based classification when explaining a trade-off.
- Account for earlier captures and promotions before describing an exchange's material balance.

Core explanations are deterministic. Optional language-model coaching is an additional path configured in settings.

## Verification and generated files

Backend regressions and PGN fixtures live in `backend/tests/`. Frontend browser suites live in `frontend/tests/`. Audit scripts in `scratch/` generate local analysis responses, reports, and screenshots.

See [Testing](docs/TESTING.md) for the current workflow. `TEST_INFRA.md` and `TEST_READY.md` retain historical calibration plans and results; they are not a certification of the current build.
