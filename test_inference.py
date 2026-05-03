<<<<<<< HEAD
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import tensorflow as tf


# Standalone inference smoke test for the uploaded Keras LSTM model.
=======
import numpy as np
import pandas as pd
import joblib
import tensorflow as tf
import os
from pathlib import Path

# Mock config for standalone test
>>>>>>> ae1a6f1 (Fix streaming port fallback, model load, prediction mappings, DB feature mapping, and tests)
MODEL_DIR = Path("model/saved")
LSTM_MODEL_PATH = MODEL_DIR / "advanced_stress_lstm.h5"
LSTM_SCALER_PATH = MODEL_DIR / "lstm_scaler.joblib"
LSTM_FEATURES_PATH = MODEL_DIR / "lstm_features.joblib"
<<<<<<< HEAD
SEQ_LENGTH = 5


def test_inference():
    print("Testing Stress Detection Inference Pipeline...")

    if not LSTM_MODEL_PATH.exists():
        print(f"ERROR: Model not found at {LSTM_MODEL_PATH}")
        return

    print("  Loading LSTM model...")
    model = tf.keras.models.load_model(str(LSTM_MODEL_PATH))

    print("  Loading scaler...")
    scaler = joblib.load(str(LSTM_SCALER_PATH))

    print("  Loading feature list...")
    features = list(joblib.load(str(LSTM_FEATURES_PATH)))
    num_features = len(features)
    print(f"  LSTM features ({num_features}): {features}")

    print("\n  Scenario 1: High Stress Input (mocked data)")
    stress_window = np.zeros((SEQ_LENGTH, num_features))
    for i, feature in enumerate(features):
        if "wpm" in feature:
            stress_window[:, i] = 80.0
        if "blink_rate" in feature:
            stress_window[:, i] = 50.0
        if "mouse_speed" in feature:
            stress_window[:, i] = 5000.0
        if "click" in feature:
            stress_window[:, i] = 30.0
        if "jitter" in feature:
            stress_window[:, i] = 1000.0
        if "ear" in feature or "openness" in feature:
            stress_window[:, i] = 0.20

    pred = _predict_window(model, scaler, features, stress_window)
    print(f"  Predicted confidence: {pred:.1%}")

    print("\n  Scenario 2: Low Stress Input (mocked data)")
    calm_window = np.zeros((SEQ_LENGTH, num_features))
    for i, feature in enumerate(features):
        if "ear" in feature or "openness" in feature:
            calm_window[:, i] = 0.40

    pred_calm = _predict_window(model, scaler, features, calm_window)
    print(f"  Predicted confidence: {pred_calm:.1%}")


def _predict_window(model, scaler, features, window):
    num_features = len(features)
    df = pd.DataFrame(window.reshape(-1, num_features), columns=features)
    scaled = scaler.transform(df)
    seq = scaled.reshape(1, SEQ_LENGTH, num_features)
    return float(model.predict(seq, verbose=0)[0][0])

=======

def test_inference():
    print("🧪 Testing Stress Detection Inference Pipeline...")
    
    if not LSTM_MODEL_PATH.exists():
        print(f"❌ Error: Model not found at {LSTM_MODEL_PATH}")
        return

    # 1. Load Model
    print("  Loading LSTM model...")
    model = tf.keras.models.load_model(str(LSTM_MODEL_PATH))
    
    # 2. Load Scaler
    print("  Loading Scaler...")
    scaler = joblib.load(str(LSTM_SCALER_PATH))
    
    # 3. Load Features
    print("  Loading Features...")
    features = list(joblib.load(str(LSTM_FEATURES_PATH)))
    num_features = len(features)
    print(f"  ✅ LSTM features ({num_features}): {features}")

    # 4. Mock a "Stress" window (High activity)
    print("\n  Scenario 1: High Stress Input (Mocked Data)")
    window = np.zeros((5, num_features))  # Use correct sequence length of 5
    
    # Fill with "stressed" values
    for i, feature in enumerate(features):
        if "wpm" in feature: window[:, i] = 80.0
        if "blink_rate" in feature: window[:, i] = 50.0
        if "mouse_speed" in feature: window[:, i] = 5000.0
        if "click" in feature: window[:, i] = 30.0
        if "jitter" in feature: window[:, i] = 1000.0
        if "ear" in feature or "openness" in feature: window[:, i] = 0.20 # Narrow eyes

    # Normalize & Predict
    df = pd.DataFrame(window.reshape(-1, num_features), columns=features)
    scaled = scaler.transform(df)
    seq = scaled.reshape(1, 5, num_features)  # Use correct sequence length of 5
    
    pred = model.predict(seq, verbose=0)[0][0]
    print(f"  🔮 Predicted Confidence: {pred:.1%}")

    # 5. Mock a "Calm" window (No activity)
    print("\n  Scenario 2: Low Stress Input (Zeros/Low Data)")
    window_calm = np.zeros((5, num_features))  # Use correct sequence length of 5
    for i, feature in enumerate(features):
        if "ear" in feature or "openness" in feature: window_calm[:, i] = 0.40 # Open eyes

    df_calm = pd.DataFrame(window_calm.reshape(-1, num_features), columns=features)
    scaled_calm = scaler.transform(df_calm)
    seq_calm = scaled_calm.reshape(1, 10, num_features)
    pred_calm = model.predict(seq_calm, verbose=0)[0][0]
    print(f"  🔮 Predicted Confidence: {pred_calm:.1%}")
>>>>>>> ae1a6f1 (Fix streaming port fallback, model load, prediction mappings, DB feature mapping, and tests)

if __name__ == "__main__":
    test_inference()
