# =============================================================
# alerts/alert_manager.py — Desktop notifications + coping messages
# Triggers alerts when stress is detected above threshold.
# Enforces 10-minute cooldown to avoid notification fatigue.
# Logs every alert to SQLite for dashboard history.
# =============================================================

import logging
import time
import random
from datetime import datetime, timedelta
from typing import Optional, Dict
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).resolve().parent.parent))
from config import (
    ALERT_COOLDOWN_MINUTES,
    ALERT_COPING_MESSAGES,
    STRESS_CONFIDENCE_THRESHOLD,
    DASHBOARD_TITLE,
)
from database.db_queries import log_alert, get_last_alert_time

logger = logging.getLogger(__name__)


# =============================================================
# ALERT MANAGER
# =============================================================

class AlertManager:
    """
    Manages the full alert lifecycle:
    1. Check if stress confidence exceeds threshold
    2. Check cooldown (no repeat within ALERT_COOLDOWN_MINUTES)
    3. Pick a coping message (rotating, never repeats consecutively)
    4. Send desktop notification via plyer
    5. Log alert to SQLite

    Usage:
        manager = AlertManager(user_id=1, session_id=1)
        manager.maybe_alert(confidence=0.85)
    """

    def __init__(self, user_id: int, session_id: int,
                 threshold: float = STRESS_CONFIDENCE_THRESHOLD):
        self.user_id    = user_id
        self.session_id = session_id
        self.threshold  = threshold

        # Track last alert time in memory (faster than DB check every call)
        self._last_alert_time: Optional[datetime] = None
        self._message_index: int = 0          # Rotates through coping messages
        self._alert_count:   int = 0          # Total alerts sent this session
        self._notifier_available: bool = True  # Set False if plyer fails

        # Pre-shuffle messages so rotation feels natural
        self._messages = ALERT_COPING_MESSAGES.copy()
        random.shuffle(self._messages)

        # Load last alert time from DB on init (handles app restarts)
        self._sync_last_alert_from_db()

    # ----------------------------------------------------------
    # PUBLIC API
    # ----------------------------------------------------------

    def maybe_alert(self, confidence: float) -> Optional[Dict]:
        """
        Main entry point — call this with every new prediction.
        Sends alert only if: confidence > threshold AND cooldown passed.

        Args:
            confidence: Model output, 0.0–1.0

        Returns:
            Alert dict if alert was sent, None otherwise.
        """
        if confidence < self.threshold:
            return None

        if not self._cooldown_passed():
            remaining = self._cooldown_remaining_minutes()
            logger.debug(
                f"Alert suppressed — cooldown active "
                f"({remaining:.1f} min remaining)"
            )
            return None

        # Pick next coping message (rotating)
        message = self._next_message()

        # Send desktop notification
        self._send_notification(confidence, message)

        # Log to SQLite
        try:
            log_alert(
                session_id=    self.session_id,
                user_id=       self.user_id,
                confidence=    confidence,
                coping_message=message,
            )
        except Exception as e:
            logger.warning(f"Could not log alert to DB: {e}")

        # Update in-memory state
        self._last_alert_time = datetime.now()
        self._alert_count += 1

        alert = {
            "timestamp":    datetime.now().isoformat(),
            "confidence":   round(confidence, 4),
            "message":      message,
            "alert_number": self._alert_count,
        }

        logger.info(
            f"ALERT #{self._alert_count} sent "
            f"(conf={confidence:.1%}) — \"{message[:50]}...\""
        )
        return alert

    def update_threshold(self, new_threshold: float):
        """Allow Streamlit Settings page to change sensitivity."""
        self.threshold = max(0.0, min(1.0, new_threshold))
        logger.info(f"Alert threshold updated to {self.threshold:.0%}")

    @property
    def alert_count(self) -> int:
        return self._alert_count

    @property
    def last_alert_time(self) -> Optional[datetime]:
        return self._last_alert_time

    @property
    def cooldown_active(self) -> bool:
        return not self._cooldown_passed()

    @property
    def cooldown_remaining_seconds(self) -> float:
        return self._cooldown_remaining_minutes() * 60

    # ----------------------------------------------------------
    # COOLDOWN LOGIC
    # ----------------------------------------------------------

    def _cooldown_passed(self) -> bool:
        """Return True if enough time has passed since the last alert."""
        if self._last_alert_time is None:
            return True
        elapsed = datetime.now() - self._last_alert_time
        return elapsed >= timedelta(minutes=ALERT_COOLDOWN_MINUTES)

    def _cooldown_remaining_minutes(self) -> float:
        """Return minutes remaining in the current cooldown."""
        if self._last_alert_time is None:
            return 0.0
        elapsed  = (datetime.now() - self._last_alert_time).total_seconds()
        cooldown = ALERT_COOLDOWN_MINUTES * 60
        return max(0.0, (cooldown - elapsed) / 60)

    def _sync_last_alert_from_db(self):
        """Load last alert timestamp from DB — handles app restarts gracefully."""
        try:
            last = get_last_alert_time(self.user_id)
            if last:
                self._last_alert_time = last
                logger.debug(f"Last alert loaded from DB: {last}")
        except Exception as e:
            logger.debug(f"Could not sync last alert time: {e}")

    # ----------------------------------------------------------
    # MESSAGE ROTATION
    # ----------------------------------------------------------

    def _next_message(self) -> str:
        """
        Return the next coping message in rotation.
        Cycles through all messages before repeating any.
        """
        message = self._messages[self._message_index % len(self._messages)]
        self._message_index += 1

        # Re-shuffle when we've cycled through all messages
        if self._message_index % len(self._messages) == 0:
            random.shuffle(self._messages)

        return message

    # ----------------------------------------------------------
    # DESKTOP NOTIFICATION
    # ----------------------------------------------------------

    def _send_notification(self, confidence: float, message: str):
        """
        Send a desktop notification using plyer.
        Falls back to console print if plyer is unavailable.
        """
        if not self._notifier_available:
            self._console_fallback(confidence, message)
            return

        try:
            from plyer import notification

<<<<<<< HEAD
            stress_pct = int(confidence * 100)
            title = "Stress Alert"
            body = f"Current stress: {stress_pct}%\n{message}"

            notification.notify(
                title=   title,
                message= body,
                app_name=DASHBOARD_TITLE,
                timeout= 10,          # Notification stays for 10 seconds
            )
            logger.info(f"Desktop notification sent: {title} ({stress_pct}%)")
=======
            # Stress level label for title
            stress_pct = int(confidence * 100)
            title = f"Stress Alert — {stress_pct}% confidence"

            notification.notify(
                title=   title,
                message= message,
                app_name=DASHBOARD_TITLE,
                timeout= 10,          # Notification stays for 10 seconds
            )
            logger.info(f"Desktop notification sent: {title}")
>>>>>>> ae1a6f1 (Fix streaming port fallback, model load, prediction mappings, DB feature mapping, and tests)

        except ImportError:
            logger.warning(
                "plyer not installed — notifications disabled. "
                "Run: pip install plyer"
            )
            self._notifier_available = False
            self._console_fallback(confidence, message)

        except Exception as e:
            # Some systems block notifications (no display, headless)
            logger.warning(f"Notification failed ({e}) — using console fallback")
            self._notifier_available = False
            self._console_fallback(confidence, message)

    def _console_fallback(self, confidence: float, message: str):
        """Print alert to console if desktop notifications aren't available."""
        print(f"\n{'='*55}")
<<<<<<< HEAD
        print("  STRESS ALERT")
        print(f"  Current stress: {confidence:.0%}")
        print(f"  Message: {message}")
=======
        print(f"  STRESS DETECTED — {confidence:.0%} confidence")
        print(f"  INFO: {message}")
>>>>>>> ae1a6f1 (Fix streaming port fallback, model load, prediction mappings, DB feature mapping, and tests)
        print(f"{'='*55}\n")


# =============================================================
# STANDALONE ALERT SENDER (used by Streamlit for manual test)
# =============================================================

def send_test_alert(user_id: int = 0, session_id: int = 0):
    """Send a test notification to verify plyer works on the machine."""
    manager = AlertManager(user_id=user_id, session_id=session_id, threshold=0.0)
    manager._last_alert_time = None   # Bypass cooldown for test
    result = manager.maybe_alert(confidence=0.85)
    if result:
        print(f"Test alert sent: {result['message']}")
    else:
        print("Test alert failed — check plyer installation")
    return result


# =============================================================
# ALERT HISTORY (for Streamlit dashboard)
# =============================================================

def get_alert_summary(user_id: int, date: str = None) -> Dict:
    """
    Return alert statistics for the dashboard.

    Args:
        user_id: User to query
        date:    YYYY-MM-DD string. Defaults to today.

    Returns:
        Dict with count, messages used, avg confidence, timestamps
    """
    from database.db_queries import get_alerts_for_day
    import pandas as pd

    if date is None:
        date = datetime.now().strftime("%Y-%m-%d")

    df = get_alerts_for_day(user_id, date)

    if df.empty:
        return {
            "total_alerts":    0,
            "avg_confidence":  0.0,
            "messages_used":   [],
            "timestamps":      [],
            "first_alert":     None,
            "last_alert":      None,
        }

    return {
        "total_alerts":   len(df),
        "avg_confidence": round(df["confidence"].mean(), 3),
        "messages_used":  df["coping_message"].tolist(),
        "timestamps":     df["timestamp"].tolist(),
        "first_alert":    df["timestamp"].iloc[0],
        "last_alert":     df["timestamp"].iloc[-1],
    }


# =============================================================
# SELF-TEST
# =============================================================

if __name__ == "__main__":
    import ast
    from database.db_setup import create_tables
    from database.db_queries import create_user, start_session

    # ---- Structural checks ----
    print("Checking alert_manager.py structure...")
    with open(__file__) as f:
        source = f.read()
    tree      = ast.parse(source)
    classes   = [n.name for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
    functions = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]

    assert "AlertManager"    in classes,   "Missing AlertManager class"
    assert "send_test_alert" in functions, "Missing send_test_alert"
    assert "get_alert_summary" in functions
    print("  All classes and functions present")

    # ---- Cooldown logic ----
    print("\nTesting cooldown logic...")
    create_tables()
    uid = create_user("alert_test_user")
    sid = start_session(uid)

    manager = AlertManager(user_id=uid, session_id=sid, threshold=0.70)

    # Should alert — first time, no cooldown
    assert manager._cooldown_passed() == True
    print("  First alert: cooldown passes")

    # Simulate a recent alert
    manager._last_alert_time = datetime.now()
    assert manager._cooldown_passed() == False
    remaining = manager._cooldown_remaining_minutes()
    assert remaining > 0
    print(f"  Cooldown active: {remaining:.1f} min remaining")

    # ---- Threshold check ----
    print("\nTesting threshold logic...")
    manager._last_alert_time = None   # Reset cooldown
    result = manager.maybe_alert(confidence=0.50)  # Below threshold
    assert result is None
    print("  Below threshold (0.50 < 0.70): no alert sent")

    # ---- Message rotation ----
    print("\nTesting message rotation...")
    seen = set()
    for i in range(len(ALERT_COPING_MESSAGES)):
        msg = manager._next_message()
        seen.add(msg)
    assert len(seen) == len(ALERT_COPING_MESSAGES), \
        f"Not all messages rotated — only {len(seen)} unique"
    print(f"  All {len(ALERT_COPING_MESSAGES)} messages rotated correctly")

    # ---- Update threshold ----
    manager.update_threshold(0.90)
    assert manager.threshold == 0.90
    print("  Threshold update works")

<<<<<<< HEAD
    print("\nALL ALERT MANAGER TESTS PASSED")
=======
    print("\nALL ALERT MANAGER TESTS PASSED")
>>>>>>> ae1a6f1 (Fix streaming port fallback, model load, prediction mappings, DB feature mapping, and tests)
