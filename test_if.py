import joblib
import numpy as np
import pandas as pd
from pathlib import Path

MODEL_DIR = Path("model/saved")
EYE_MODEL_PATH = MODEL_DIR / "eye_generic.joblib"
MOUSE_MODEL_PATH = MODEL_DIR / "mouse_generic.joblib"

def test_if():
    print("🧪 Testing Isolation Forest Models...")
    
    # 1. Eye Model
    print("\n  Scenario: High Blink Rate (Stress)")
    if EYE_MODEL_PATH.exists():
        eye_data = joblib.load(str(EYE_MODEL_PATH))
        model = eye_data["model"] if isinstance(eye_data, dict) else eye_data
        scaler = eye_data.get("scaler") if isinstance(eye_data, dict) else None
        
        # Blink rate = 50, duration = 200, stability = 0.2
        vals = np.array([[50.0, 0.2, 0.8]])
        features = ["blink_rate", "eye_aspect_ratio", "gaze_stability"]
        if scaler:
            vals = scaler.transform(pd.DataFrame(vals, columns=features))
        
        pred = model.predict(vals)[0] # -1 = stressed, 1 = calm
        print(f"  Eye Prediction: {'STRESS (-1)' if pred == -1 else 'CALM (+1)'}")
    else:
        print("  ❌ Eye model missing")

    # 2. Mouse Model
    print("\n  Scenario: High Jitter (Stress)")
    if MOUSE_MODEL_PATH.exists():
        ms_data = joblib.load(str(MOUSE_MODEL_PATH))
        model = ms_data["model"] if isinstance(ms_data, dict) else ms_data
        scaler = ms_data.get("scaler") if isinstance(ms_data, dict) else None
        
        # Mouse speed = 5000, jitter = 1500
        vals = np.array([[5000.0, 1500.0, 1.0, 0.1, 50.0]])
        features = ["mouse_speed", "mouse_jitter", "mouse_smoothness", "click_hesitation", "clicks_per_minute"]
        if scaler:
            vals = scaler.transform(pd.DataFrame(vals, columns=features))
        
        pred = model.predict(vals)[0]
        print(f"  Mouse Prediction: {'STRESS (-1)' if pred == -1 else 'CALM (+1)'}")
    else:
        print("  ❌ Mouse model missing")

if __name__ == "__main__":
    test_if()
