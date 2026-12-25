<a href="https://supode.co/apps/chesstutor">
  <img align="right" src="./listed.svg" alt="Listed on Supode" height="42" />
</a>
# ChessTutor

**Chess analysis that explains the move, the consequence, and the better choice.**

Created and maintained by **Priyank Shaw**.

ChessTutor is a local chess learning application that combines Stockfish analysis with concise, position-specific explanations. Import a game, review its critical moments, explore alternatives on the board, or practise against an adjustable computer opponent.

The aim is practical understanding: identify the piece under pressure, the defender that moved, the square a pawn controls, or the tactic an alternative prevents.

## Features

### Understand your games

- Import games by pasting or uploading PGN, or fetch recent public games from Chess.com and Lichess.
- Follow real analysis progress, such as **3 / 32 moves analysed**, before opening the completed review. Progress streams from the server over the same request without polling or extra engine searches.
- Review move classifications, accuracy estimates, an evaluation graph, and opening information.
- Read explanations that name affected pieces and squares, including attacks, defenders, pawn weaknesses, exchanges, forks, and mate threats.
- Compare what a move leaves undone with the engine alternative's concrete job. Ratings use paired search scores when available; a newly discovered forced mate still takes priority.
- Compare the recorded game with legal analysis variations. Suggested replies are identified separately from the moves actually played.
- Try a better move on the board, then reveal the recommended solution.
- Copy the complete game PGN or export an explored variation separately.

### Choose how explanations read

| Setting | Behaviour |
| --- | --- |
| **Complete explanation** | Adds the relevant purpose or consequence while keeping feedback concise. |
| **Use piece names** | Reads `Nxb4` as “Knight captures on b4”. Move lists and exported PGN keep standard notation. |
| **Analysis depth** | Adjusts the amount of engine search used for game review. |

Settings save locally. Explanation preferences update existing feedback without repeating engine analysis. The desktop Coach panel scrolls internally so longer feedback does not move the navigation controls. Phone summaries stay brief inside a fixed coaching bubble.

### Play against Stockfish

Choose **1800**, **2000**, **2200**, **2500**, or **Maximum Stockfish**, then select a colour and think time. Play supports legal chess moves, all promotion choices, undoing a turn, resignation, draw handling, PGN export, and reviewing the completed game.

Rated opponents use Stockfish's strength controls. These are approximate engine strength targets, not verified Chess.com or FIDE ratings. Maximum Stockfish plays the first move of its principal variation at the selected search time; a longer search can change that recommendation.

### A focused review workspace

Responsive board sizing, themes, sound controls, keyboard navigation, and Back/Forward navigation support reviewing games on desktop and smaller screens. A live board and opening explorer are also available.

Review advances one move per click with the **>** button, Right Arrow, or Space. Book, best, great, and brilliant moves hide automatic arrows. Other moves use blue for the played move, light green for the engine alternative, and dashed red for a legal tactical reply. The red arrow shows a possible capture or check, which may differ from the reply played in the game.

On phones, the home menu and game review fit the visible viewport without page scrolling. Board sizing considers both width and height, leaving room for coaching, player names, and stable move controls; landscape review places the board beside the coach. When the engine recommends a different move, swipe the coaching bubble or tap **Best** to compare it with the played move. A move matching the engine recommendation gets one explanation. The mobile summary focuses on player results and move quality, and import forms fit the screen without horizontal scrolling. PGN export, board flipping, and detailed analysis lines are available from the options menu. The desktop review workspace keeps its two-column layout.

## Quick start

The primary local setup is Windows. You need:

- **Python 3.11–3.13**; the regression suite has been run with Python 3.13.
- **Node.js 22.12 or later** and npm, compatible with the frontend's Vite dependency.
- The bundled Stockfish executable at `backend/bin/stockfish.exe`.

From the project root, run these commands in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

cd frontend
npm ci
npm run build
cd ..

.\.venv\Scripts\python.exe run.py
```

Open **http://127.0.0.1:8000**. The launcher also opens the browser automatically.

After setup, you can double-click **`start.bat`**. It uses the project's virtual environment when available. After changing frontend source, run `npm run build` again before using the Python launcher.

Core game review and computer play run locally once dependencies and the engine are installed. Online profile imports, opening explorer requests, optional cloud coaching, and installation downloads require network access.

## Development

Run the API and frontend in separate terminals for live frontend updates.

**Terminal 1 — project root:**

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

**Terminal 2 — frontend:**

```powershell
cd frontend
npm run dev
```

Visit **http://localhost:5173**. Vite proxies local API requests to port 8000. For a separately hosted API, configure `VITE_API_BASE_URL` using [frontend/.env.example](frontend/.env.example).

## Verification

Run backend regressions from the project root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s backend/tests -v
```

Check the frontend:

```powershell
cd frontend
npm run lint
npm run build
node tests/explanation_words.mjs
```

See [Testing](docs/TESTING.md) for real-engine audits, browser tests, fixture preparation, and responsive-layout checks. Google Chrome is required for the Puppeteer browser suites.

## Project layout

```text
ChessTutor/
├── backend/
│   ├── bin/              Stockfish executable
│   ├── data/             Opening data and books
│   ├── engine/           Evaluation, classification, and explanation logic
│   ├── services/         Game analysis, imports, and opening explorer
│   ├── tests/            Regression tests and PGN fixtures
│   └── main.py           FastAPI application
├── frontend/
│   ├── public/           Board assets and icons
│   ├── src/              React interface, hooks, and utilities
│   └── tests/            Browser and notation tests
├── docs/TESTING.md       Current testing workflow
├── tools/               Reproducible engine and explanation audits
├── artifacts/           Generated local audit output (ignored)
├── DEPLOYMENT.md         Separate frontend/API deployment
├── PROJECT.md            Architecture overview
├── run.py                Local server launcher
└── start.bat             Windows launcher
```

The application uses **React 19**, **Vite 8**, **Tailwind CSS 4**, **FastAPI**, **python-chess**, and **Stockfish**. The review engine and computer opponent use separate engine processes.

## Keyboard shortcuts

| Key | Action |
| --- | --- |
| Right / Left arrow | Next / previous move |
| Up / Down arrow | First / last position |
| Space | Next move |
| F | Flip the board |

## Scope and limitations

Move labels, accuracy scores, and performance ratings are ChessTutor's own engine-based estimates. They may differ from other chess services. Close alternatives can change order between searches, and explanations cover the verified consequences detected by the application rather than every strategic consideration in a position.

Optional AI coaching can be configured in Engine & Analysis Settings using Ollama or a Gemini API key. Default explanations do not require an external language model.

## License and acknowledgements

The application source is licensed under [Apache License 2.0](LICENSE). Bundled third-party engines, assets, datasets, and dependencies retain their respective licensing terms.

ChessTutor builds on Stockfish and the open-source libraries listed in its Python requirements and frontend package manifest. It is an independent project and is not affiliated with Chess.com or Lichess.
