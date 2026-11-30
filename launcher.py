"""One-click launcher for SLEEVE AI (used by "Start SLEEVE AI.bat").

Starts the FastAPI backend (which also serves the built website) and opens the browser.
"""
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
HOST = "127.0.0.1"
PORTS = range(5000, 5011)


def is_sleeve_ai(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://{HOST}:{port}/api/health", timeout=1) as r:
            return b'"status":"ok"' in r.read()
    except Exception:
        return False


def port_free(port: int) -> bool:
    with socket.socket() as s:
        return s.connect_ex((HOST, port)) != 0


def open_when_ready(port: int) -> None:
    for _ in range(240):  # up to ~2 min (first start loads a 347 MB model lazily; health is instant)
        if is_sleeve_ai(port):
            webbrowser.open(f"http://{HOST}:{port}/")
            print(f"\n  SLEEVE AI is running:  http://{HOST}:{port}/", flush=True)
            print("  Keep this window open while you use the app. Close it to stop SLEEVE AI.\n", flush=True)
            return
        time.sleep(0.5)
    print("\n  The server did not start in time. Scroll up for error messages.\n")


def main() -> None:
    for port in PORTS:
        if is_sleeve_ai(port):
            print(f"SLEEVE AI is already running on port {port}; opening the browser.")
            webbrowser.open(f"http://{HOST}:{port}/")
            time.sleep(2)
            return
    port = next((p for p in PORTS if port_free(p)), None)
    if port is None:
        sys.exit("No free port between 5000 and 5010. Close other programs and try again.")

    if not (BACKEND / ".env").exists() and (BACKEND / ".env.example").exists():
        (BACKEND / ".env").write_text((BACKEND / ".env.example").read_text())

    os.chdir(BACKEND)
    sys.path.insert(0, str(BACKEND))
    print("Starting SLEEVE AI ... (the first start can take a few seconds)", flush=True)
    threading.Thread(target=open_when_ready, args=(port,), daemon=True).start()

    import uvicorn
    uvicorn.run("app.main:app", host=HOST, port=port, log_level="warning")


if __name__ == "__main__":
    main()
