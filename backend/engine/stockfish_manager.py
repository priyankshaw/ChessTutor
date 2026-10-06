import os
import sys
import shutil
import zipfile
import io
import urllib.request
import logging

logger = logging.getLogger(__name__)

BIN_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bin")
STOCKFISH_EXE = os.path.join(BIN_DIR, "stockfish.exe")

STOCKFISH_URL = (
    "https://github.com/official-stockfish/Stockfish/releases/download/sf_19/stockfish-windows-x86-64-universal.zip"
)

def ensure_stockfish() -> str:
    """Ensures Stockfish is installed and returns path to executable."""
    if os.path.exists(STOCKFISH_EXE) and os.path.isfile(STOCKFISH_EXE):
        return STOCKFISH_EXE

    # Check system PATH
    system_sf = shutil.which("stockfish")
    if system_sf:
        return system_sf

    os.makedirs(BIN_DIR, exist_ok=True)
    logger.info("Stockfish binary not found. Downloading Stockfish for Windows...")
    print(f"Downloading Stockfish to {STOCKFISH_EXE} ...")

    try:
        req = urllib.request.Request(
            STOCKFISH_URL,
            headers={"User-Agent": "ChessTutor/1.0"}
        )
        with urllib.request.urlopen(req) as resp:
            data = resp.read()
        
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            # Find the .exe inside zip
            exe_member = None
            for name in z.namelist():
                if name.lower().endswith(".exe"):
                    exe_member = name
                    break
            
            if not exe_member:
                raise RuntimeError("No .exe found in downloaded Stockfish zip")
            
            with open(STOCKFISH_EXE, "wb") as f:
                f.write(z.read(exe_member))
                
        logger.info(f"Stockfish installed successfully at {STOCKFISH_EXE}")
        print(f"Stockfish installed successfully at {STOCKFISH_EXE}")
        return STOCKFISH_EXE
    except Exception as e:
        logger.error(f"Failed to auto-download Stockfish: {e}")
        print(f"Warning: Stockfish download failed ({e}). Engine analysis will use heuristic fallback.")
        return ""

if __name__ == "__main__":
    path = ensure_stockfish()
    print("Stockfish path:", path)
