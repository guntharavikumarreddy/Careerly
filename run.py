"""Launch the compiled app or run its isolated API tests. No Node server required."""

import importlib.util
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
sys.path[:0] = [str(BACKEND), str(BACKEND / "vendor")]
os.chdir(ROOT)
HOST = "127.0.0.1"
PORT = int(os.getenv("CAREERLY_PORT", "8421"))
URL = f"http://{HOST}:{PORT}"
BROWSE = "--no-browser" not in sys.argv


def running():
    try:
        with urllib.request.urlopen(URL + "/api/health", timeout=0.8) as r:
            return json.load(r).get("name") == "Careerly"
    except (OSError, ValueError):
        return False


def open_browser():
    for _ in range(120):
        if running():
            webbrowser.open(URL)
            return
        time.sleep(0.4)


def setup():
    required = [
        "fastapi",
        "uvicorn",
        "sqlalchemy",
        "sklearn",
        "multipart",
        "requests",
        "bs4",
        "httpx",
        "argon2",
        "pydantic",
        "dotenv",
        "docx",
        "jwt",
        "pypdf",
        "apscheduler",
        "PIL",
        "piper_tts",
    ]
    if all(importlib.util.find_spec(m) for m in required):
        return
    local = ROOT / ".venv"
    exe = local / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    print(
        "Installing missing packages in a project-only Python environment. Internet is needed for setup.",
        flush=True,
    )
    if not exe.exists():
        subprocess.check_call([sys.executable, "-m", "venv", str(local)])
    if "--installed" in sys.argv:
        raise RuntimeError("Some required Python modules are missing. See README.md.")
    subprocess.check_call(
        [str(exe), "-m", "pip", "install", "-r", str(BACKEND / "requirements.txt")]
    )
    raise SystemExit(
        subprocess.call([str(exe), str(ROOT / "run.py"), "--installed", *sys.argv[1:]])
    )


def main():
    if sys.version_info < (3, 11):
        raise SystemExit("Install Python 3.11 or later. Python 3.14 is recommended.")
    stop_file = ROOT / f".stop-{PORT}"
    if "--stop" in sys.argv:
        if running():
            stop_file.touch()
            print("Requested shutdown of this Careerly installation.")
        else:
            print("Careerly is already stopped.")
        return
    if "--test" not in sys.argv and running():
        print("Careerly is already running at", URL)
        if BROWSE:
            webbrowser.open(URL)
        return
    setup()
    if "--test" in sys.argv:
        import unittest

        suite = unittest.defaultTestLoader.discover(str(BACKEND / "tests"))
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        raise SystemExit(0 if result.wasSuccessful() else 1)
    if not (ROOT / "frontend" / "dist" / "index.html").exists():
        raise SystemExit("Build the frontend first. Run npm ci and npm run build in frontend.")
    print("Starting Careerly at", URL, "\nKeep this window open. Press Ctrl+C to stop.", flush=True)
    import uvicorn

    stop_file.unlink(missing_ok=True)
    server = uvicorn.Server(uvicorn.Config("app.main:app", host=HOST, port=PORT, access_log=False))

    def watch_stop_file():
        while not server.should_exit:
            if stop_file.is_file():
                server.should_exit = True
                stop_file.unlink(missing_ok=True)
                return
            time.sleep(0.5)

    threading.Thread(target=watch_stop_file, daemon=True).start()
    if BROWSE:
        threading.Thread(target=open_browser, daemon=True).start()
    server.run()


if __name__ == "__main__":
    main()
