import sqlite3
import pandas as pd
from config import DB_PATH

# Connect to DB
conn = sqlite3.connect(DB_PATH)

# Show all tables
tables = [
    "users", "sessions", "dataset_records", "keyboard_data", 
    "mouse_data", "eye_data", "stress_predictions", "alerts_log", 
    "import_log", "data_integration_summary"
]
print("\nTables in DB:")
print(tables)

# Show sample data from each table
for table in tables:
    print(f"\n--- {table} ---")
    df = pd.read_sql(f"SELECT * FROM {table} LIMIT 5;", conn)
    print(df)

conn.close()