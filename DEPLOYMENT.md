# Deploying ChessTutor

**Creator and maintainer: Priyank Shaw**

ChessTutor can run locally as one application or use a separately hosted frontend and API. Local installation is described in [README.md](README.md).

## Local development

Run the backend on port 8000 and Vite on port 5173 in separate terminals. Vite proxies API requests to the backend. No frontend environment variable is required for this setup.

```powershell
# Project root
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

```powershell
# Second terminal
cd frontend
npm run dev
```

## Separate frontend hosting

| Setting | Value |
| --- | --- |
| Project directory | `frontend` |
| Install command | `npm ci` |
| Build command | `npm run build` |
| Output directory | `dist` |
| Environment variable | `VITE_API_BASE_URL=https://your-api-host.example` |

Set the API URL before building. Vite embeds it in the generated JavaScript, so changing the URL requires another build. The repository includes Vercel configurations for both the root and `frontend/` layouts; use the configuration that matches the host's selected project directory.

The frontend bundle is static. Native Stockfish searches run in the backend, so deploying the frontend alone does not provide analysis or computer play.

## Backend container

The [Dockerfile](Dockerfile) builds a Linux API image with Python and the distribution's Stockfish package. Its engine version can differ from the Stockfish 19 binary bundled for local Windows use.

```powershell
docker build -t chesstutor-api .
docker run --rm -p 8000:8000 chesstutor-api
```

The container serves the API on port 8000. This image does not build or include the frontend; host the frontend separately and configure its API URL.

The Docker build excludes the Windows executable. `/usr/games` is included in the container's `PATH` so the installed Linux Stockfish executable can be found.

## Runtime configuration

| Setting | Location | Purpose |
| --- | --- | --- |
| `VITE_API_BASE_URL` | Frontend build environment | URL of a separately hosted API; empty for same-origin API access. |
| `PORT` | Container environment | API listen port; defaults to `8000`. |
| Stockfish executable | Backend system path | Native engine required for full analysis and computer play. |

For health checks, request **`/api/status`** and check both the HTTP response and `stockfish_ready`. An online API with `stockfish_ready: false` is not ready for full engine analysis.

Stockfish searches use CPU and memory. Choose host resources appropriate for the number of users; local operation remains the primary workflow. The current API has no authentication or rate limiting and permits all CORS origins. A shared public deployment needs deployment-specific access controls.
