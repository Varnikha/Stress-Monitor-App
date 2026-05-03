# =============================================================
# main.py — Entry point
# Run: python main.py
# Steps: check deps → setup DB → import CSV → launch Streamlit
# =============================================================

import sys
import subprocess
import logging
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s  %(levelname)s  %(message)s",
                    datefmt="%H:%M:%S")
logger = logging.getLogger(__name__)

REQUIRED_PACKAGES = {
    "streamlit":   "streamlit",
    "tensorflow":  "tensorflow",
    "numpy":       "numpy",
    "pandas":      "pandas",
    "plotly":      "plotly",
    "sklearn":     "scikit-learn",
    "cv2":         "opencv-python",
    "mediapipe":   "mediapipe",
    "pynput":      "pynput",
    "plyer":       "plyer",
    "joblib":      "joblib",
}


def check_dependencies() -> bool:
    missing = []
    for imp, pip in REQUIRED_PACKAGES.items():
        try:
            __import__(imp)
        except ImportError:
            missing.append(pip)
    if missing:
        print(f"\n{'='*55}")
        print("  Missing packages — install with:")
        print(f"  pip install {' '.join(missing)}")
        print(f"{'='*55}\n")
        return False
    logger.info("All dependencies installed.")
    return True


def setup_database():
    from database.db_setup import create_tables
    from database.db_queries import create_user
    create_tables()
    uid = create_user("default_user")
    logger.info(f"Database ready (user_id={uid})")
    return uid


def import_dataset():
    """Import unified_stress_dataset.csv into SQLite (once only)."""
    from database.db_queries import import_dataset_to_sqlite, is_dataset_imported
    from config import UNIFIED_DATASET_PATH

    if is_dataset_imported():
        logger.info("Dataset already in SQLite — skipping import.")
        return

    if not UNIFIED_DATASET_PATH.exists():
        print(f"\n{'='*55}")
        print("  ⚠️  DATASET NOT FOUND")
        print(f"  Place unified_stress_dataset.csv in:")
        print(f"  {UNIFIED_DATASET_PATH}")
        print(f"{'='*55}\n")
        return

    rows = import_dataset_to_sqlite()
    logger.info(f"Dataset imported: {rows:,} rows into SQLite")


def check_models():
    """Warn if model files are missing."""
    from config import LSTM_MODEL_PATH, LSTM_SCALER_PATH, MODEL_DIR

    missing = []
    for path, name in [
        (LSTM_MODEL_PATH,  "advanced_stress_lstm.h5"),
        (LSTM_SCALER_PATH, "lstm_scaler.joblib"),
    ]:
        if not path.exists():
            missing.append(name)

    if missing:
        print(f"\n{'='*55}")
        print("  ⚠️  MODEL FILES NOT FOUND")
        print(f"  Copy these files to {MODEL_DIR}:")
        for m in missing:
            print(f"    - {m}")
        print("  (also copy: lstm_features.joblib, eye_generic.joblib,")
        print("   mouse_generic.joblib, default_user.joblib)")
        print(f"{'='*55}\n")
    else:
        logger.info("Model files found.")


def launch_dashboard(port: int = 8501):
    import time
    app_path = Path(__file__).resolve().parent / "app.py"
    logger.info(f"Launching Streamlit dashboard on port {port}...")
    print(f"\n{'='*55}")
    print("  Real-Time Stress Monitor")
    print(f"  Opening at http://localhost:{port}")
    print(f"{'='*55}\n")

    # Try the specified port first, then try alternative ports if it fails
    ports_to_try = [port, port + 1, port + 2, 8502, 8503, 8504, 8505]
    for try_port in ports_to_try:
        try:
            logger.info(f"Trying port {try_port}...")
            # Start Streamlit in background
            process = subprocess.Popen([
                sys.executable, "-m", "streamlit", "run", str(app_path),
                f"--server.port={try_port}",
                "--server.headless=false",
                "--browser.gatherUsageStats=false",
                "--theme.base=dark",
                "--theme.primaryColor=#7c6af7",
                "--theme.backgroundColor=#0f1117",
                "--theme.secondaryBackgroundColor=#1a1d27",
                "--theme.textColor=#eaeaea",
            ])

            # Wait a few seconds to see if it starts successfully
            time.sleep(3)

            # Check if process is still running (if port was available, it should be)
            if process.poll() is None:
                logger.info(f"Successfully started on port {try_port}")
                # Keep the process running in background
                try:
                    process.wait()
                except KeyboardInterrupt:
                    logger.info("Stopping Streamlit...")
                    process.terminate()
                    process.wait()
                break
            else:
                logger.warning(f"Port {try_port} in use or failed to start")
                continue

        except Exception as e:
            logger.warning(f"Failed to start on port {try_port}: {e}")
            continue

    # If all manual ports failed, try auto-assignment as last resort
    if process.poll() is not None:
        logger.warning("All manual ports failed, trying auto-assignment...")
        try:
            process = subprocess.Popen([
                sys.executable, "-m", "streamlit", "run", str(app_path),
                "--server.port=0",  # Auto-find available port
                "--server.headless=false",
                "--browser.gatherUsageStats=false",
                "--theme.base=dark",
                "--theme.primaryColor=#7c6af7",
                "--theme.backgroundColor=#0f1117",
                "--theme.secondaryBackgroundColor=#1a1d27",
                "--theme.textColor=#eaeaea",
            ])
            time.sleep(3)
            if process.poll() is None:
                logger.info("Successfully started with auto-assigned port")
                try:
                    process.wait()
                except KeyboardInterrupt:
                    logger.info("Stopping Streamlit...")
                    process.terminate()
                    process.wait()
            else:
                logger.error("Even auto-port assignment failed")
                raise RuntimeError("Could not start Streamlit on any port")
        except Exception as e:
            logger.error(f"Auto-port assignment failed: {e}")
            raise


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Stress Monitor")
    parser.add_argument("--skip-checks", action="store_true")
    parser.add_argument("--port", type=int, default=8501)
    parser.add_argument("--analyze-dataset", action="store_true",
                        help="Run batch analysis on dataset before launching")
    args = parser.parse_args()

    print(f"\n{'='*55}")
    print("  Real-Time Mental Stress Monitoring System")
    print(f"{'='*55}\n")

    if not args.skip_checks:
        if not check_dependencies():
            sys.exit(1)

    setup_database()
    import_dataset()
    check_models()

    if args.analyze_dataset:
        logger.info("Running dataset analysis before launch...")
        from model.predict import HistoricalPredictor
        pred = HistoricalPredictor()
        summary = pred.run_dataset_analysis()
        print(f"\n  Dataset analysis complete:")
        print(f"  Total: {summary.get('total',0):,} windows")
        print(f"  Stress: {summary.get('stressed',0):,} ({summary.get('stress_pct',0)}%)")
        print(f"  Calm:   {summary.get('calm',0):,}\n")

    try:
        launch_dashboard(args.port)
    except KeyboardInterrupt:
        print("\nStress Monitor stopped.")
    except subprocess.CalledProcessError as e:
        logger.error(f"Failed to launch: {e}")
        sys.exit(1)