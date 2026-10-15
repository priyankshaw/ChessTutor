import os
import sys
import asyncio
import webbrowser
import threading
import time
import subprocess
import socket
import urllib.request
import uvicorn

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

PORT = 8000
HOST = "127.0.0.1"
URL = f"http://{HOST}:{PORT}"

def ensure_port_available(port=PORT):
    """Check availability without stopping the application that owns this port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind((HOST, port))

def ensure_frontend():
    """Ensure frontend dist is built."""
    dist_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend", "dist")
    if not os.path.exists(dist_dir) or not os.path.exists(os.path.join(dist_dir, "index.html")):
        print("Frontend dist not found. Building production bundle...")
        frontend_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend")
        subprocess.run(["npm", "run", "build"], cwd=frontend_dir, shell=True, check=True)

def wait_and_open_browser(timeout=25):
    """Wait for server to actively return HTTP 200 before launching browser to avoid 'site cant be reached'."""
    health_url = f"{URL}/api/status"
    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            with urllib.request.urlopen(health_url, timeout=1) as resp:
                if resp.status == 200:
                    print("\n" + "=" * 60)
                    print(f"ChessTutor is online at: {URL}")
                    print("Opening browser automatically...")
                    print("=" * 60 + "\n")
                    webbrowser.open(URL)
                    return
        except Exception:
            time.sleep(0.3)
    webbrowser.open(URL)

def main():
    try:
        ensure_port_available(PORT)
    except OSError:
        print(f"Cannot start ChessTutor: {URL} is already in use or unavailable. Close the other server and retry.")
        return 1
    ensure_frontend()
    threading.Thread(target=wait_and_open_browser, daemon=True).start()
    
    dev_mode = "--dev" in sys.argv
    uvicorn.run("backend.main:app", host=HOST, port=PORT, reload=dev_mode, log_level="info")

if __name__ == "__main__":
    sys.exit(main())
