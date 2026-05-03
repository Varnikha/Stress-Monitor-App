# =============================================================
# analysis/realtime_analysis.py — Live monitoring pipeline
# Ties together all 3 collectors + predictor + alert manager
# into one session manager that Streamlit starts/stops.
#
# CRITICAL: All heavy work runs in daemon threads.
# Streamlit only reads from queues — never starts threads on re-run.
# =============================================================

import threading
import queue
import time
import logging
from datetime import datetime
from typing import Optional, Dict
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).resolve().parent.parent))
from config import (
    STRESS_CONFIDENCE_THRESHOLD,
    COLLECTION_WINDOW_SECONDS,
)
from collectors.keyboard_collector import KeyboardCollector
from collectors.mouse_collector    import MouseCollector
from collectors.eye_collector      import EyeCollector
from model.predict                 import RealTimePredictor
from alerts.alert_manager          import AlertManager
from database.db_queries           import (
    start_session, end_session,
    get_session_count,
)
from model.personalize             import maybe_personalize

logger = logging.getLogger(__name__)


class FanoutQueue:
    """Broadcast queue writes to multiple destination queues."""

    def __init__(self, *targets: queue.Queue):
        self._targets = [q for q in targets if q is not None]

    def put_nowait(self, item):
        for target in self._targets:
            try:
                target.put_nowait(item)
            except queue.Full:
                # Drop stale data for this consumer only.
                continue


# =============================================================
# SESSION MANAGER
# One instance per monitoring session.
# Streamlit creates this once and stores it in session_state.
# =============================================================

class SessionManager:
    """
    Manages one complete monitoring session:
    - Starts all 3 collectors in background threads
    - Starts real-time predictor thread
    - Routes predictions to AlertManager
    - Exposes queues for Streamlit to read live data
    - Cleans up everything on stop()

    Usage (in Streamlit):
        if "session_mgr" not in st.session_state:
            mgr = SessionManager(user_id=uid)
            mgr.start()
            st.session_state["session_mgr"] = mgr

        # Read latest data (non-blocking)
        prediction = st.session_state["session_mgr"].latest_prediction
        sensor_snapshot = st.session_state["session_mgr"].latest_sensors
    """

    def __init__(
        self,
        user_id:   int,
        mode:      str   = "monitor",     # "monitor" or "baseline"
        threshold: float = STRESS_CONFIDENCE_THRESHOLD,
        enable_keyboard: bool = True,
        enable_mouse: bool = True,
        enable_eye: bool = True,
    ):
        self.user_id    = user_id
        self.mode       = mode
        self.threshold  = threshold
        self.enable_keyboard = enable_keyboard
        self.enable_mouse = enable_mouse
        self.enable_eye = enable_eye
        self.session_id: Optional[int] = None

        # ---- Shared queues ----
        # Sensor batches are broadcast to dedicated queues so UI and
        # predictor do not compete and starve each other.
        self._sensor_queue_predictor: queue.Queue = queue.Queue(maxsize=100)
        self._sensor_queue_ui:        queue.Queue = queue.Queue(maxsize=100)
        self.sensor_queue = FanoutQueue(
            self._sensor_queue_predictor,
            self._sensor_queue_ui,
        )
        self.prediction_queue: queue.Queue = queue.Queue(maxsize=50)

        # ---- Component instances ----
        self._keyboard  = None
        self._mouse     = None
        self._eye       = None
        self._predictor = None
        self._alert_mgr = None

        # ---- State ----
        self._running        = False
        self._start_time:    Optional[datetime] = None
        self._alert_thread:  Optional[threading.Thread] = None

        # ---- Latest snapshots (updated by _alert_loop) ----
        self._latest_prediction: Dict = {}
        self._latest_sensors:    Dict = {"keyboard": {}, "mouse": {}, "eye": {}}
        self._lock = threading.Lock()

    # ----------------------------------------------------------
    # PUBLIC API
    # ----------------------------------------------------------

    def start(self):
        """
        Start all collectors + predictor in background threads.
        Safe to call only once — guards against double-start.
        """
        if self._running:
            logger.warning("SessionManager already running.")
            return

        # Create DB session record
        get_model_version = lambda uid=None: "personalized" if uid and __import__("config").USER_MODEL_PATH(uid).exists() else "base"
        model_ver    = get_model_version(self.user_id)
        self.session_id = start_session(
            user_id=      self.user_id,
            mode=         self.mode,
            model_version=model_ver,
        )
        self._running    = True
        self._start_time = datetime.now()

        logger.info(
            f"Session {self.session_id} started "
            f"(user={self.user_id}, mode={self.mode}, model={model_ver})"
        )

        # ---- Start collectors ----
        if self.enable_keyboard:
            self._keyboard = KeyboardCollector(
                session_id=   self.session_id,
                user_id=      self.user_id,
                output_queue= self.sensor_queue,
            )
            self._keyboard.start()
        else:
            logger.info("Keyboard collector disabled by settings.")

        if self.enable_mouse:
            self._mouse = MouseCollector(
                session_id=   self.session_id,
                user_id=      self.user_id,
                output_queue= self.sensor_queue,
            )
            self._mouse.start()
        else:
            logger.info("Mouse collector disabled by settings.")

        if self.enable_eye:
            self._eye = EyeCollector(
                session_id=   self.session_id,
                user_id=      self.user_id,
                output_queue= self.sensor_queue,
            )
            self._eye.start()
        else:
            logger.info("Eye collector disabled by settings.")

        # ---- Start predictor (skip in baseline mode) ----
        if self.mode == "monitor":
            self._predictor = RealTimePredictor(
                session_id=       self.session_id,
                user_id=          self.user_id,
                sensor_queue=     self._sensor_queue_predictor,
                prediction_queue= self.prediction_queue,
                model_version=    model_ver,
            )
            self._predictor.start()

            # ---- Alert manager ----
            self._alert_mgr = AlertManager(
                user_id=    self.user_id,
                session_id= self.session_id,
                threshold=  self.threshold,
            )

        # ---- Live routing thread ----
        # Always update latest sensors for the UI (monitor + baseline).
        self._alert_thread = threading.Thread(
            target=self._alert_loop,
            daemon=True,
            name="AlertRouter"
        )
        self._alert_thread.start()

        logger.info("All components started.")

    def stop(self):
        """
        Gracefully stop all components and close the DB session.
        Triggers personalization check in background.
        """
        if not self._running:
            return

        self._running = False
        logger.info(f"Stopping session {self.session_id}...")

        # Stop collectors
        for collector in [self._keyboard, self._mouse, self._eye]:
            if collector:
                try:
                    collector.stop()
                except Exception as e:
                    logger.warning(f"Collector stop error: {e}")

        # Stop predictor
        if self._predictor:
            try:
                self._predictor.stop()
            except Exception as e:
                logger.warning(f"Predictor stop error: {e}")

        # Close DB session
        if self.session_id:
            try:
                end_session(self.session_id)
                logger.info(f"Session {self.session_id} closed in DB.")
            except Exception as e:
                logger.warning(f"Could not close session in DB: {e}")

        # Trigger personalization check in background
        threading.Thread(
            target=maybe_personalize,
            args=(self.user_id,),
            daemon=True,
            name="PostSessionPersonalize"
        ).start()

        logger.info("SessionManager fully stopped.")

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def session_duration_seconds(self) -> float:
        if self._start_time is None:
            return 0.0
        return (datetime.now() - self._start_time).total_seconds()

    @property
    def latest_prediction(self) -> Dict:
        """Thread-safe read of the most recent prediction."""
        with self._lock:
            return self._latest_prediction.copy()

    @property
    def latest_sensors(self) -> Dict:
        """Thread-safe read of the most recent sensor snapshot."""
        with self._lock:
            return self._latest_sensors.copy()

    def update_threshold(self, new_threshold: float):
        """Update alert sensitivity at runtime from Streamlit Settings."""
        self.threshold = new_threshold
        if self._alert_mgr:
            self._alert_mgr.update_threshold(new_threshold)

    # ----------------------------------------------------------
    # ALERT ROUTING LOOP
    # Reads predictions, updates latest snapshot, fires alerts
    # ----------------------------------------------------------

    def _alert_loop(self):
        """
        Continuously reads from prediction_queue.
        Updates latest_prediction for Streamlit.
        Fires AlertManager when stress is detected.
        Also drains UI sensor queue to update latest_sensors snapshot.
        """
        while self._running:
            # ---- Drain UI sensor queue for live display ----
            try:
                while True:
                    sensor_item = self._sensor_queue_ui.get_nowait()
                    sensor_type = sensor_item.get("type")
                    if sensor_type in ("keyboard", "mouse", "eye"):
                        with self._lock:
                            self._latest_sensors[sensor_type] = sensor_item["data"]
            except queue.Empty:
                pass

            # ---- Process one prediction ----
            try:
                prediction = self.prediction_queue.get(timeout=0.5)
                with self._lock:
                    self._latest_prediction = prediction

                # Fire alert if stressed
                if self._alert_mgr and prediction.get("label") == 1:
                    conf = prediction.get("final_confidence", prediction.get("confidence", 0.0))
                    self._alert_mgr.maybe_alert(conf)

            except queue.Empty:
                pass  # No prediction yet — normal during warm-up

            except Exception as e:
                logger.error(f"Alert loop error: {e}", exc_info=True)


# =============================================================
# STREAMLIT INTEGRATION HELPERS
# These functions are called directly from app.py.
# They safely manage the SessionManager in st.session_state
# to prevent duplicate thread spawning on Streamlit re-runs.
# =============================================================

def get_or_create_session(user_id: int, mode: str = "monitor",
                           threshold: float = STRESS_CONFIDENCE_THRESHOLD,
                           enable_keyboard: bool = True,
                           enable_mouse: bool = True,
                           enable_eye: bool = True,
                           session_state: dict = None) -> SessionManager:
    """
    Return existing SessionManager from session_state, or create a new one.
    This is the safe way to start a session from Streamlit — prevents
    duplicate threads when Streamlit re-runs the script on interaction.

    Args:
        user_id:       User's ID
        mode:          "monitor" or "baseline"
        threshold:     Alert confidence threshold
        enable_keyboard/mouse/eye:
                       Sensor toggles from Settings page
        session_state: Pass st.session_state here

    Returns:
        Running SessionManager instance
    """
    if session_state is None:
        session_state = {}

    key = f"session_mgr_{user_id}"

    # Return existing running session
    if key in session_state and session_state[key].is_running:
        return session_state[key]

    # Create and start a new session
    mgr = SessionManager(
        user_id=user_id,
        mode=mode,
        threshold=threshold,
        enable_keyboard=enable_keyboard,
        enable_mouse=enable_mouse,
        enable_eye=enable_eye,
    )
    mgr.start()
    session_state[key] = mgr
    return mgr


def stop_session(user_id: int, session_state: dict = None):
    """
    Safely stop and remove a session from session_state.
    Called when user clicks Stop in Streamlit.
    """
    if session_state is None:
        return

    key = f"session_mgr_{user_id}"
    mgr = session_state.get(key)
    if mgr:
        mgr.stop()
        del session_state[key]


def get_live_snapshot(user_id: int, session_state: dict = None) -> Dict:
    """
    Return a combined snapshot of latest sensors + prediction.
    Called by Streamlit Page 1 (Live Monitor) on each refresh.

    Returns:
        Dict with: prediction, keyboard, mouse, eye, duration, is_running
    """
    if session_state is None:
        return _empty_snapshot()

    key = f"session_mgr_{user_id}"
    mgr = session_state.get(key)

    if not mgr or not mgr.is_running:
        return _empty_snapshot()

    sensors    = mgr.latest_sensors
    prediction = mgr.latest_prediction

    return {
        "is_running":  True,
        "duration_s":  mgr.session_duration_seconds,
        "prediction":  prediction,
        "keyboard":    sensors.get("keyboard", {}),
        "mouse":       sensors.get("mouse",    {}),
        "eye":         sensors.get("eye",      {}),
        "stress_level": prediction.get("stress_level", "calm"),
        "confidence":   prediction.get("final_confidence", prediction.get("confidence", 0.0)),
    }


def _empty_snapshot() -> Dict:
    """Return a zero-value snapshot when no session is running."""
    return {
        "is_running":  False,
        "duration_s":  0.0,
        "prediction":  {},
        "keyboard":    {},
        "mouse":       {},
        "eye":         {},
        "stress_level": "calm",
        "confidence":   0.0,
    }


# =============================================================
# SELF-TEST
# =============================================================

if __name__ == "__main__":
    import ast

    print("Checking realtime_analysis.py structure...")
    with open(__file__) as f:
        source = f.read()

    tree      = ast.parse(source)
    classes   = [n.name for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
    functions = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]

    req_classes = ["SessionManager"]
    req_funcs   = [
        "get_or_create_session", "stop_session",
        "get_live_snapshot", "_empty_snapshot",
    ]

    for c in req_classes:
        assert c in classes, f"Missing class: {c}"
        print(f"  Class: {c}")
    for f in req_funcs:
        assert f in functions, f"Missing function: {f}"
        print(f"  Function: {f}")

    # Test empty snapshot
    snap = _empty_snapshot()
    assert snap["is_running"]   == False
    assert snap["confidence"]   == 0.0
    assert snap["stress_level"] == "calm"
    print("  Empty snapshot structure correct")

    # Test session_state key pattern
    state = {}
    uid   = 42
    key   = f"session_mgr_{uid}"
    assert key == "session_mgr_42"
    print(f"  session_state key pattern: '{key}'")

    # Test get_live_snapshot with no session
    result = get_live_snapshot(user_id=uid, session_state=state)
    assert result["is_running"] == False
    print("  get_live_snapshot returns empty when no session active")

    print("\nREALTIME_ANALYSIS CHECKS PASSED")