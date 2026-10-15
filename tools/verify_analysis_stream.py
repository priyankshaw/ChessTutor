"""Verify real HTTP progress using an isolated local server and native Stockfish."""
import json
import socket
import threading
import time
from pathlib import Path

import httpx
import uvicorn

from backend.main import app
from tools.paths import ARTIFACT_DIR


def main():
    listener = socket.socket()
    listener.bind(('127.0.0.1', 0))
    listener.listen()
    port = listener.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, log_level='error'))
    worker = threading.Thread(target=server.run, kwargs={'sockets': [listener]}, daemon=True)
    worker.start()
    try:
        deadline = time.monotonic() + 10
        while not server.started:
            if time.monotonic() > deadline:
                raise RuntimeError('Test server failed to start.')
            time.sleep(0.02)
        with httpx.Client(base_url=f'http://127.0.0.1:{port}', timeout=120) as client:
            pgn = Path('backend/tests/data/slav_time_win_review.pgn').read_text(encoding='utf-8')
            progress = []
            result = None
            start = time.monotonic()
            first_update = None
            with client.stream('POST', '/api/analyze', headers={'Accept': 'application/x-ndjson'}, json={'pgn': pgn, 'depth': 16}) as response:
                response.raise_for_status()
                assert response.headers['content-type'].startswith('application/x-ndjson')
                assert response.headers['cache-control'] == 'no-store, no-transform'
                for line in response.iter_lines():
                    event = json.loads(line)
                    if event['type'] == 'progress':
                        first_update = first_update if first_update is not None else time.monotonic() - start
                        progress.append(event)
                        if event['completed_plies'] == 6:
                            print(f"Live: {event['completed_moves']} / {event['total_moves']} moves analysed before completion.", flush=True)
                    elif event['type'] == 'complete':
                        result = event['data']
                    elif event['type'] == 'error':
                        raise AssertionError(event['detail'])
            assert [event['completed_plies'] for event in progress] == list(range(64))
            assert all(event['total_moves'] == 32 and event['total_plies'] == 63 for event in progress)
            assert progress[6]['completed_moves'] == 3
            assert progress[-1]['completed_moves'] == 32
            assert len(result['positions']) == 63
            assert first_update < time.monotonic() - start
            (ARTIFACT_DIR / 'progress_stream_verified.json').write_text(json.dumps(result), encoding='utf-8')
            print(f'PASS: native Stockfish, 64 live progress packets, 63 positions, first update in {first_update:.2f}s.', flush=True)
            legacy = client.post('/api/analyze', json={'pgn': '1. d4 d5 *'})
            assert legacy.headers['content-type'].startswith('application/json')
            assert len(legacy.json()['positions']) == 2
            empty = client.post('/api/analyze', headers={'Accept': 'application/x-ndjson'}, json={'pgn': ''})
            assert empty.status_code == 400
            print('PASS: existing JSON API and HTTP validation preserved.', flush=True)
    finally:
        server.should_exit = True
        worker.join(timeout=10)
        listener.close()


if __name__ == '__main__':
    main()
