
import sys
from pathlib import Path

# Add project root to sys.path
project_root = Path(r"c:\Users\HP\Desktop\Stress-monitoring--main\Stress-monitoring--main")
sys.path.append(str(project_root))

from alerts.alert_manager import send_test_alert

print("Attempting to send a test alert notification...")
try:
    result = send_test_alert(user_id=1, session_id=1)
    if result:
        print(f"Success! Alert message: {result['message']}")
        print("A desktop notification should have appeared on your screen.")
    else:
        print("Alert was not sent (possibly due to internal logic).")
except Exception as e:
    print(f"An error occurred while sending the alert: {e}")
