# =============================================================
# desktop_app.py - Background desktop launcher
#
# Runs the existing stress monitor pipeline without opening Streamlit.
# If pystray + Pillow are installed, it exposes a small system tray menu.
# Otherwise it runs as a lightweight console background process.
# =============================================================

import argparse
import logging
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))

from analysis.realtime_analysis import SessionManager
from config import STRESS_CONFIDENCE_THRESHOLD
from database.db_queries import create_user, get_user
from database.db_setup import create_tables


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)s  %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


@dataclass
class DesktopConfig:
    username: str
    threshold: float
    baseline_seconds: int
    enable_keyboard: bool
    enable_mouse: bool
    enable_eye: bool
    start_dashboard: bool
    dashboard_port: int
    no_tray: bool


class DesktopStressApp:
    """Small desktop/background wrapper around the existing SessionManager."""

    def __init__(self, config: DesktopConfig):
        self.config = config
        self.user_id: Optional[int] = None
        self.session: Optional[SessionManager] = None
        self.dashboard_process: Optional[subprocess.Popen] = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()

    def initialize(self):
        create_tables()
        existing = get_user(self.config.username)
        self.user_id = create_user(self.config.username)
        logger.info("User ready: %s (user_id=%s)", self.config.username, self.user_id)

        if existing is None and self.config.baseline_seconds > 0:
            self._run_baseline_phase()

        self.start_monitoring()

        if self.config.start_dashboard:
            self.open_dashboard()

    def _run_baseline_phase(self):
        logger.info(
            "New user detected. Starting baseline collection for %s seconds.",
            self.config.baseline_seconds,
        )
        baseline = self._new_session(mode="baseline")
        baseline.start()
        try:
            self._stop_event.wait(self.config.baseline_seconds)
        finally:
            baseline.stop()
        logger.info("Baseline collection complete.")

    def _new_session(self, mode: str) -> SessionManager:
        return SessionManager(
            user_id=self.user_id,
            mode=mode,
            threshold=self.config.threshold,
            enable_keyboard=self.config.enable_keyboard,
            enable_mouse=self.config.enable_mouse,
            enable_eye=self.config.enable_eye,
        )

    def start_monitoring(self):
        with self._lock:
            if self.session and self.session.is_running:
                return
            self.session = self._new_session(mode="monitor")
            self.session.start()
        logger.info("Background stress monitoring started.")

    def stop_monitoring(self):
        with self._lock:
            if self.session:
                self.session.stop()
                self.session = None
        logger.info("Background stress monitoring stopped.")

    def open_dashboard(self):
        if self.dashboard_process and self.dashboard_process.poll() is None:
            return

        app_path = Path(__file__).resolve().parent / "app.py"
        cmd = [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            str(app_path),
            f"--server.port={self.config.dashboard_port}",
            "--server.headless=false",
            "--browser.gatherUsageStats=false",
        ]
        self.dashboard_process = subprocess.Popen(cmd)
        logger.info("Dashboard opening at http://localhost:%s", self.config.dashboard_port)

    def status_text(self) -> str:
        if not self.session or not self.session.is_running:
            return "Stopped"
        snap = self.session.latest_prediction
        confidence = snap.get("final_confidence", snap.get("confidence", 0.0))
        level = snap.get("stress_level", "warming up")
        duration = int(self.session.session_duration_seconds)
        return f"Running | {level} | {confidence:.0%} | {duration // 60}m {duration % 60}s"

    def stop(self):
        self._stop_event.set()
        self.stop_monitoring()
        if self.dashboard_process and self.dashboard_process.poll() is None:
            self.dashboard_process.terminate()
        logger.info("Desktop stress app stopped.")

    def run_forever(self):
        logger.info("Status: %s", self.status_text())
        while not self._stop_event.wait(10):
            logger.info("Status: %s", self.status_text())


def run_with_tray(app: DesktopStressApp) -> bool:
    """Run system tray UI. Returns False if tray dependencies are unavailable."""
    try:
        import pystray
        from PIL import Image, ImageDraw
    except ImportError:
        return False

    def make_icon():
        image = Image.new("RGB", (64, 64), "#1a1d27")
        draw = ImageDraw.Draw(image)
        draw.ellipse((12, 12, 52, 52), fill="#7c6af7")
        draw.rectangle((29, 22, 35, 44), fill="#ffffff")
        return image

    def on_start(icon, item):
        app.start_monitoring()

    def on_stop(icon, item):
        app.stop_monitoring()

    def on_dashboard(icon, item):
        app.open_dashboard()

    def on_quit(icon, item):
        app.stop()
        icon.stop()

    menu = pystray.Menu(
        pystray.MenuItem(lambda item: app.status_text(), None, enabled=False),
        pystray.MenuItem("Start Monitoring", on_start),
        pystray.MenuItem("Stop Monitoring", on_stop),
        pystray.MenuItem("Open Dashboard", on_dashboard),
        pystray.MenuItem("Quit", on_quit),
    )
    icon = pystray.Icon("stress_monitor", make_icon(), "Stress Monitor", menu)
    logger.info("System tray app started.")
    icon.run()
    return True


def parse_args() -> DesktopConfig:
    parser = argparse.ArgumentParser(description="Run Stress Monitor as a desktop background app")
    parser.add_argument("--user", default="default_user", help="Local username/profile name")
    parser.add_argument("--threshold", type=float, default=STRESS_CONFIDENCE_THRESHOLD)
    parser.add_argument("--baseline-minutes", type=float, default=2.0)
    parser.add_argument("--disable-keyboard", action="store_true")
    parser.add_argument("--disable-mouse", action="store_true")
    parser.add_argument("--disable-eye", action="store_true")
    parser.add_argument("--dashboard", action="store_true", help="Open Streamlit dashboard too")
    parser.add_argument("--port", type=int, default=8501)
    parser.add_argument("--no-tray", action="store_true", help="Run in console mode")
    args = parser.parse_args()

    return DesktopConfig(
        username=args.user,
        threshold=max(0.0, min(1.0, args.threshold)),
        baseline_seconds=max(0, int(args.baseline_minutes * 60)),
        enable_keyboard=not args.disable_keyboard,
        enable_mouse=not args.disable_mouse,
        enable_eye=not args.disable_eye,
        start_dashboard=args.dashboard,
        dashboard_port=args.port,
        no_tray=args.no_tray,
    )


def main():
    config = parse_args()
    app = DesktopStressApp(config)

    def handle_shutdown(signum, frame):
        app.stop()
        raise SystemExit(0)

    signal.signal(signal.SIGINT, handle_shutdown)
    signal.signal(signal.SIGTERM, handle_shutdown)

    app.initialize()

    if not config.no_tray and run_with_tray(app):
        return

    logger.info("Tray dependencies unavailable or disabled. Running in console mode.")
    logger.info("Install pystray and Pillow to enable the system tray menu.")
    try:
        app.run_forever()
    finally:
        app.stop()


if __name__ == "__main__":
    main()
