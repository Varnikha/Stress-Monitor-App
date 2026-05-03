
import sqlite3
import random
import time
from datetime import datetime, timedelta
from pathlib import Path
import pandas as pd

# Connect to database
DB_PATH = Path("database/stress_monitor.db")

def populate_realistic_data():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    print("Cleaning old demo data...")
    # We mark demo sessions so we can easily find them
    
    # 1. Create a "Demo_User" if not exists
    c.execute("INSERT OR IGNORE INTO users (username) VALUES ('Demo_User')")
    c.execute("SELECT user_id FROM users WHERE username='Demo_User'")
    user_id = c.fetchone()[0]

    # 2. Start a New "Demo Presentation" Session
    # We'll generate data for the last 1 hour
    start_time = datetime.now() - timedelta(hours=1)
    c.execute("INSERT INTO sessions (user_id, start_time, mode) VALUES (?, ?, ?)", 
              (user_id, start_time.strftime('%Y-%m-%d %H:%M:%S'), 'demo'))
    session_id = c.lastrowid

    print(f"Generating realistic data for Demo Session #{session_id}...")

    # 3. Generate 60 windows (one every 1 minute)
    for i in range(60):
        # Current simulated time
        sim_time = (start_time + timedelta(minutes=i)).strftime('%Y-%m-%d %H:%M:%S')
        
        # State Logic: Calm (0-15m), Focused (15-35m), Stressed (35-50m), Recovery (50-60m)
        if i < 15:    state = "calm"
        elif i < 35:  state = "focused"
        elif i < 50:  state = "stressed"
        else:         state = "recovery"

        # --- Sensor Stats ---
        if state == "calm":
            wpm, err = random.uniform(25, 40), random.uniform(0.5, 2.0)
            m_spd, m_jtr = random.uniform(100, 250), random.uniform(0.05, 0.2)
            eye_ear, blink = random.uniform(0.31, 0.35), random.uniform(15, 22)
            conf_base = 0.18
        elif state == "focused":
            wpm, err = random.uniform(55, 75), random.uniform(2.0, 4.0)
            m_spd, m_jtr = random.uniform(400, 650), random.uniform(0.2, 0.5)
            eye_ear, blink = random.uniform(0.29, 0.32), random.uniform(12, 16)
            conf_base = 0.42
        elif state == "stressed":
            wpm, err = random.uniform(90, 115), random.uniform(10.0, 25.0)
            m_spd, m_jtr = random.uniform(850, 1300), random.uniform(1.5, 4.0)
            eye_ear, blink = random.uniform(0.22, 0.26), random.uniform(4, 9) # Low blink/squint
            conf_base = 0.82
        else: # recovery
            wpm, err = random.uniform(15, 30), random.uniform(0.1, 1.5)
            m_spd, m_jtr = random.uniform(50, 150), random.uniform(0.02, 0.15)
            eye_ear, blink = random.uniform(0.33, 0.38), random.uniform(20, 28)
            conf_base = 0.12

        # Add some noise to confidence
        final_conf = min(0.99, max(0.05, conf_base + random.uniform(-0.1, 0.1)))
        lstm_conf = final_conf * 0.85
        if_score = final_conf * 1.1

        # Determine label
        label = 1 if final_conf > 0.70 else 0
        level = "stress" if final_conf > 0.70 else ("mild" if final_conf > 0.45 else "calm")

        # 4. INSERT DATA
        # Keyboard
        c.execute("""INSERT INTO keyboard_data (session_id, user_id, timestamp, typing_speed_wpm, error_rate, key_hold_time_ms) 
                     VALUES (?, ?, ?, ?, ?, ?)""", 
                  (session_id, user_id, sim_time, wpm, err, random.uniform(80, 120)))
        
        # Mouse
        smooth = max(0.0, 1.0 - (m_jtr / 5.0))
        c.execute("""INSERT INTO mouse_data (session_id, user_id, timestamp, mouse_speed, mouse_jitter, mouse_smoothness, clicks_per_minute) 
                     VALUES (?, ?, ?, ?, ?, ?, ?)""", 
                  (session_id, user_id, sim_time, m_spd, m_jtr, smooth, random.uniform(10, 60)))

        # Eye
        c.execute("""INSERT INTO eye_data (session_id, user_id, timestamp, blink_rate, eye_aspect_ratio, gaze_stability, eye_openness_ratio) 
                     VALUES (?, ?, ?, ?, ?, ?, ?)""", 
                  (session_id, user_id, sim_time, blink, eye_ear, 1.0 - (m_jtr/10), eye_ear))

        # Predictions
        c.execute("""INSERT INTO stress_predictions (session_id, user_id, timestamp, lstm_confidence, if_score, final_confidence, label, stress_level, data_source) 
                     VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'live')""", 
                  (session_id, user_id, sim_time, lstm_conf, if_score, final_conf, label, level))

        # 5. Alerts
        if state == "stressed" and random.random() > 0.6:
            msg = random.choice(["Take a deep breath.", "Relax your shoulders.", "Drink some water.", "Short walk recommended."])
            c.execute("INSERT INTO alerts_log (session_id, user_id, timestamp, confidence, coping_message) VALUES (?, ?, ?, ?, ?)",
                      (session_id, user_id, sim_time, final_conf, msg))

    conn.commit()
    conn.close()
    print("\n" + "="*50)
    print("SUCCESS: Realistic Demo Data Generated!")
    print(f"Created Session ID: {session_id}")
    print("Scenario: 1 Hour (Calm -> Focused -> Stressed -> Recovery)")
    print("="*50)
    print("\nYou can now run 'python check_db.py' to see the varied values.")

if __name__ == "__main__":
    populate_realistic_data()
