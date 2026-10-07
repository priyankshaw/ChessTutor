# ChessTutor frontend

The React interface for **ChessTutor**, created and maintained by **Priyank Shaw**.

The frontend contains the review board, move coach, game imports, computer-play interface, opening explorer, and local preferences. It uses React 19, Vite 8, Tailwind CSS 4, chess.js, and Lucide icons.

## Setup

Use Node.js 22.12 or later. From this directory:

```powershell
npm ci
npm run dev
```

Start the FastAPI backend on port 8000 in a separate terminal. Visit **http://localhost:5173**. Vite proxies `/api` and `/pieces` to `http://127.0.0.1:8000`.

## Commands

| Command | Purpose |
| --- | --- |
| `npm run dev` | Start the development server with live updates. |
| `npm run build` | Create the production bundle in `dist/`. |
| `npm run preview` | Preview the production bundle; configure an API URL when the backend is hosted separately. |
| `npm run lint` | Check application source and test scripts with Oxlint. |
| `node tests/explanation_words.mjs` | Verify notation expansion and White/Black wording. |

## API configuration

Copy [.env.example](.env.example) to `.env` and set `VITE_API_BASE_URL` when using a separately hosted backend. Leave it empty for the Vite development proxy or when FastAPI serves the built frontend.

Vite embeds this value when building the bundle. Rebuild after changing it. Environment files are ignored by Git; the example remains versioned.

## Source layout

- `src/components/`: board, coaching, review, imports, settings, and play controls.
- `src/hooks/`: responsive board sizing and workspace navigation.
- `src/utils/`: notation, PGN export, pieces, sound, and material helpers.
- `tests/`: browser verification and notation tests.
- `public/`: icons and chess-piece assets copied into the production bundle.

Browser tests require Google Chrome and, for several suites, real analysis fixtures prepared through the running backend. See [Testing](../docs/TESTING.md), [the project README](../README.md), and [Deployment](../DEPLOYMENT.md).
