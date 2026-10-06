# ChessTutor Web Deployment Guide

ChessTutor is completely decoupled into a standalone **Vite + React 19 Frontend** (ready for Vercel/Netlify) and a **FastAPI + Stockfish 19 Backend** (ready for Render/Railway/Fly.io/Docker).

---

## 1. Local Development (No `.bat` file needed)

You can run the web app directly in your terminal/IDE:

### Terminal 1: Backend Server (FastAPI + Stockfish)
```bash
# In project root:
uvicorn backend.main:app --reload --port 8000
```
*Runs at `http://127.0.0.1:8000` with Stockfish 19 NNUE.*

### Terminal 2: Frontend Dev Server (React + Vite)
```bash
# In frontend directory:
cd frontend
npm run dev
```
*Opens at `http://localhost:5173` with instant Hot-Module-Reloading (HMR).*  
*Vite automatically proxies `/api` and `/pieces` to port 8000.*

---

## 2. Deploy Frontend to Vercel (Free)

The frontend is 100% configured for Vercel with [`frontend/vercel.json`](file:///d:/Applications/ChessTutor/frontend/vercel.json).

### Option A: Via GitHub (Recommended)
1. Push your repository to GitHub.
2. Go to [Vercel Dashboard](https://vercel.com/new).
3. Import your repository.
4. Set **Root Directory** to `frontend`.
5. Under **Environment Variables**, add:
   - `VITE_API_BASE_URL`: URL of your hosted backend (e.g., `https://chesstutor-api.onrender.com`).
6. Click **Deploy**.

### Option B: Via Vercel CLI
```bash
cd frontend
npm install -g vercel
vercel
```

---

## 3. Deploy Backend (Render, Railway, or Fly.io)

The backend includes a production [`Dockerfile`](file:///d:/Applications/ChessTutor/Dockerfile) with Stockfish preinstalled and [`requirements.txt`](file:///d:/Applications/ChessTutor/requirements.txt).

### Deploying on Render (Free)
1. Create a free account at [render.com](https://render.com).
2. Click **New +** $\to$ **Web Service**.
3. Connect your GitHub repository.
4. Select **Docker** environment (it automatically detects [`Dockerfile`](file:///d:/Applications/ChessTutor/Dockerfile)).
5. Set Health Check Path to `/api/status`.
6. Click **Create Web Service**.
7. Copy your backend URL (e.g. `https://chesstutor-backend.onrender.com`) and paste it as `VITE_API_BASE_URL` in your Vercel frontend!

### Deploying on Railway
1. Go to [railway.app](https://railway.app).
2. Click **New Project** $\to$ **Deploy from GitHub repo**.
3. Railway automatically builds the [`Dockerfile`](file:///d:/Applications/ChessTutor/Dockerfile) and provisions a public domain.

---

## 4. Environment Variables Reference

| Variable | Location | Description | Example |
| :--- | :--- | :--- | :--- |
| `VITE_API_BASE_URL` | Frontend (`.env` or Vercel) | Backend API endpoint | `https://chesstutor-backend.onrender.com` |
| `PORT` | Backend (Render/Railway) | Server listen port | `8000` |
