"""Start the Feeder Event Viewer and open it in the browser.

    py start_viewer.py                 Windows
    python3 start_viewer.py            Mac or Linux

Options: --port 8502, --no-browser. Press Ctrl+C to stop the app.
"""

import argparse
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HOST = "127.0.0.1"  # this PC only
START_TIMEOUT = 60  # seconds


def venv_python():
    """Return the project's own Python, so any Python can run this script."""
    if sys.platform == "win32":
        return ROOT / ".venv" / "Scripts" / "python.exe"
    return ROOT / ".venv" / "bin" / "python"


def is_healthy(url):
    """Ask Streamlit's health endpoint whether the app is ready."""
    try:
        with urllib.request.urlopen(url + "/_stcore/health", timeout=1) as reply:
            return reply.read() == b"ok"
    except OSError:  # nothing listening yet, or no answer in time
        return False


def main():
    parser = argparse.ArgumentParser(description="Start the Feeder Event Viewer.")
    parser.add_argument("--port", type=int, default=8501)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    url = f"http://{HOST}:{args.port}"

    if is_healthy(url):
        print(f"A Streamlit app is already running at {url}")
        if not args.no_browser:
            webbrowser.open(url)
        return 0

    python = venv_python()
    if not python.exists():
        print(f"No virtual environment at {python}. See the setup steps in README.md.")
        return 1

    # Headless mode skips Streamlit's first-run email prompt. It also stops
    # Streamlit opening the browser, so this script does that once it is ready.
    app = subprocess.Popen(
        [str(python), "-m", "streamlit", "run", "app.py",
         "--server.headless", "true",
         "--server.address", HOST,
         "--server.port", str(args.port)],
        cwd=ROOT,
    )
    try:
        deadline = time.monotonic() + START_TIMEOUT
        while not is_healthy(url):
            if app.poll() is not None:
                print("The app stopped before it was ready. See the messages above.")
                return 1
            if time.monotonic() > deadline:
                print(f"The app was not ready after {START_TIMEOUT} seconds.")
                return 1
            time.sleep(0.3)

        print(f"Viewer ready at {url}. Press Ctrl+C to stop.", flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        return app.wait()
    except KeyboardInterrupt:
        print("Stopping the viewer.")
        return 0
    finally:
        if app.poll() is None:
            app.terminate()
            app.wait()


if __name__ == "__main__":
    sys.exit(main())
