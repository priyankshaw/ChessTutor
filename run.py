import os
import sys
import asyncio
import webbrowser
import threading
import time
import subprocess
import urllib.request
import uvicorn

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

PORT = 8000
HOST = "127.0.0.1"
URL = f"http://{HOST}:{PORT}"

def free_port(port=PORT):
    """Ensure port is not blocked by lingering zombie processes from previous test runs."""
    if sys.platform == "win32":
        try:
            cmd = f'netstat -ano | findstr ":{port}" | findstr "LISTENING"'
            out = subprocess.check_output(cmd, shell=True, text=True, stderr=subprocess.DEVNULL)
            current_pid = str(os.getpid())
            for line in out.strip().splitlines():
                parts = line.strip().split()
                if len(parts) >= 5:
                    pid = parts[-1]
                    if pid != current_pid and pid != "0":
                        print(f"Releasing port {port} from old process PID {pid}...")
                        subprocess.run(f'taskkill /F /PID {pid}', shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass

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
    free_port(PORT)
    ensure_frontend()
    threading.Thread(target=wait_and_open_browser, daemon=True).start()
    
    dev_mode = "--dev" in sys.argv
    uvicorn.run("backend.main:app", host=HOST, port=PORT, reload=dev_mode, log_level="info")

if __name__ == "__main__":
    main()
