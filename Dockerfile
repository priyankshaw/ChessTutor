# Production Dockerfile for ChessTutor Backend
FROM python:3.11-slim

LABEL org.opencontainers.image.title="ChessTutor API" \
      org.opencontainers.image.authors="Priyank Shaw"

# Install system dependencies & Stockfish
RUN apt-get update && apt-get install -y --no-install-recommends \
    stockfish \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend application source
COPY backend/ ./backend

# Expose port (default 8000 or $PORT)
ENV PORT=8000
ENV PATH="/usr/games:${PATH}"
EXPOSE 8000

# Start FastAPI server
CMD uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}
