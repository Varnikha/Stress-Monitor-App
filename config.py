# =============================================================
# config.py — Updated to use uploaded model files + unified dataset
# =============================================================

import os
from pathlib import Path

BASE_DIR        = Path(__file__).resolve().parent
DATA_DIR        = BASE_DIR / "data"
RAW_DATA_DIR    = DATA_DIR / "raw"
MODEL_DIR       = BASE_DIR / "model" / "saved"
DB_PATH         = BASE_DIR / "database" / "stress_monitor.db"

for d in [RAW_DATA_DIR, MODEL_DIR, BASE_DIR / "database"]:
    d.mkdir(parents=True, exist_ok=True)

# ---- Your uploaded model files (place in model/saved/) ----
LSTM_MODEL_PATH    = MODEL_DIR / "advanced_stress_lstm.h5"
LSTM_SCALER_PATH   = MODEL_DIR / "lstm_scaler.joblib"
LSTM_FEATURES_PATH = MODEL_DIR / "lstm_features.joblib"
EYE_MODEL_PATH     = MODEL_DIR / "eye_generic.joblib"
MOUSE_MODEL_PATH   = MODEL_DIR / "mouse_generic.joblib"
DEFAULT_USER_MODEL = MODEL_DIR / "default_user.joblib"
USER_MODEL_PATH    = lambda user_id: MODEL_DIR / f"{user_id}_isolation_forest.joblib"

# ---- Your unified dataset (place in data/raw/) ----
UNIFIED_DATASET_PATH = RAW_DATA_DIR / "unified_stress_dataset.csv"

# ---- Database ----
DB_BATCH_INTERVAL_SECONDS = 5
DB_CONNECTION_TIMEOUT     = 10

# ---- LSTM: 8 features, seq_length=5 (from model summary) ----
LSTM_FEATURE_NAMES = [
    "blink_rate", "eye_aspect_ratio", "gaze_stability",
    "mouse_speed", "mouse_jitter", "mouse_smoothness",
    "click_hesitation", "clicks_per_minute",
]
NUM_LSTM_FEATURES = 8
LSTM_SEQ_LENGTH   = 5      # model input: (None, 5, 8)

# ---- IsolationForest feature sets ----
EYE_IF_FEATURES   = ["blink_rate", "eye_aspect_ratio", "gaze_stability"]
MOUSE_IF_FEATURES = ["mouse_speed", "mouse_jitter", "mouse_smoothness",
                     "click_hesitation", "clicks_per_minute"]
USER_IF_FEATURES  = ["blink_rate", "eye_aspect_ratio", "gaze_stability",
                     "mouse_speed", "mouse_jitter", "mouse_smoothness",
                     "click_hesitation", "clicks_per_minute",
                     "overall_activity_level", "behavioral_irregularity"]

# ---- Keyboard features (live collection + dataset, stored in SQLite) ----
KEYBOARD_FEATURES = [
    "typing_speed_wpm", "keystrokes_per_minute", "key_hold_time_ms",
    "flight_time_ms", "error_rate", "backspace_rate",
    "idle_time_sec", "key_press_variance",
]

# ---- All features in unified_stress_dataset.csv ----
DATASET_FEATURE_COLS = [
    "typing_speed_wpm", "keystrokes_per_minute", "key_hold_time_ms",
    "flight_time_ms", "error_rate", "backspace_rate",
    "idle_time_sec", "key_press_variance",
    "blink_rate", "eye_aspect_ratio", "gaze_stability",
    "mouse_speed", "mouse_jitter", "mouse_smoothness",
    "click_hesitation", "clicks_per_minute",
]
DATASET_LABEL_COL = "label"

# ---- Collection windows ----
COLLECTION_WINDOW_SECONDS  = 5
INFERENCE_INTERVAL_SECONDS = 5
INFERENCE_SEQ_LENGTH       = LSTM_SEQ_LENGTH  # = 5

# ---- Eye tracking (MediaPipe) ----
LEFT_EYE_LANDMARKS  = [362, 385, 387, 263, 373, 380]
RIGHT_EYE_LANDMARKS = [33,  160, 158, 133, 153, 144]
EAR_BLINK_THRESHOLD = 0.25
EAR_CONSEC_FRAMES   = 2

# ---- Stress thresholds ----
STRESS_CONFIDENCE_THRESHOLD = 0.70
IF_CONTAMINATION = 0.1
STRESS_LEVELS = {
    "calm":   (0.00, 0.45),
    "mild":   (0.45, 0.70),
    "stress": (0.70, 1.00),
}

# ---- Combined prediction weights ----
LSTM_WEIGHT = 0.70   # LSTM is primary predictor
IF_WEIGHT   = 0.30   # IsolationForest is secondary

# ---- Alerts ----
ALERT_COOLDOWN_MINUTES = 10
ALERT_COPING_MESSAGES = [
    "Take a deep breath. Inhale 4s, hold 4s, exhale 4s.",
    "Step away from the screen for 5 minutes.",
    "Drink a glass of water right now.",
    "Try the 20-20-20 rule: look 20ft away for 20 seconds.",
    "Roll your shoulders back and sit up straight.",
    "Close your eyes and count slowly from 10 to 1.",
    "Send a quick message to someone you trust.",
    "Stand up and stretch for 2 minutes.",
    "Write down the one thing stressing you most.",
    "Smile for 10 seconds — it reduces cortisol.",
]

# ---- Dashboard ----
DASHBOARD_TITLE      = "Real-Time Stress Monitor"
DASHBOARD_REFRESH_MS = 2000
STRESS_COLOR_MAP = {
    "calm":   "#2ecc71",
    "mild":   "#f39c12",
    "stress": "#e74c3c",
}

# ---- Personalization ----
MIN_SESSIONS_FOR_PERSONALIZATION = 3
MIN_WINDOWS_FOR_PERSONALIZATION  = 50

# ---- Logging ----
LOG_LEVEL = "INFO"
LOG_FILE  = BASE_DIR / "stress_monitor.log"

# Aliases for backwards compatibility with preprocessing.py
ALL_FEATURES  = LSTM_FEATURE_NAMES   # 8 LSTM features
NUM_FEATURES  = NUM_LSTM_FEATURES    # = 8
SEQ_LENGTH    = LSTM_SEQ_LENGTH      # = 5

# ---- train.py compatibility (kept for app.py Page 4) ----
TRAIN_EPOCHS              = 50
BATCH_SIZE                = 32
LEARNING_RATE             = 0.001
EARLY_STOPPING_PATIENCE   = 7
TRAIN_SPLIT               = 0.70
VAL_SPLIT                 = 0.15
TEST_SPLIT                = 0.15
BASE_MODEL_PATH           = MODEL_DIR / "model_base.pt"
PERSONALIZED_MODEL_PATH   = lambda user_id: MODEL_DIR / f"model_personalized_{user_id}.pt"
HISTORY_PATH              = MODEL_DIR / "training_history.json"
PROCESSED_DATA_DIR        = DATA_DIR / "processed"
PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)

# ---- app.py Page 4 compatibility ----
WESAD_PATH            = RAW_DATA_DIR / "WESAD"
STRESS_IN_ACTION_PATH = RAW_DATA_DIR / "StressInAction"
DRIVEDB_PATH          = RAW_DATA_DIR / "DriveDB"

# ---- lstm_transformer.py compatibility ----
MODEL_INPUT_SIZE    = NUM_LSTM_FEATURES   # = 8
MODEL_HIDDEN_SIZE   = 128
MODEL_LSTM_LAYERS   = 2
MODEL_DROPOUT       = 0.3
TRANSFORMER_HEADS   = 4
TRANSFORMER_LAYERS  = 2
TRANSFORMER_FF_DIM  = 256
MODEL_OUTPUT_SIZE   = 1