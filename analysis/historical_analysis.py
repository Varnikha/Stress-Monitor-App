# =============================================================
# analysis/historical_analysis.py — Batch analysis of past sessions
# Loads stored SQLite data, re-runs inference, builds chart data
# for Streamlit Pages 2 (Daily Report) and 3 (Historical Analysis)
# =============================================================

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).resolve().parent.parent))

logger = logging.getLogger(__name__)


# =============================================================
# DAILY REPORT DATA BUILDER
# Powers all 5 charts on Streamlit Page 2
# =============================================================

def build_daily_report(user_id: int, date: str = None) -> Dict:
    """
    Build complete data for the Daily Report page (Page 2).
    Fetches predictions for the given date and computes all chart data.

    Args:
        user_id: User to query
        date:    YYYY-MM-DD string. Defaults to today.

    Returns:
        Dict with data for all 5 charts + summary cards
    """
    import pandas as pd
    from database.db_queries import (
        get_predictions_for_day,
        get_daily_summary,
        get_alerts_for_day,
    )

    if date is None:
        date = datetime.now().strftime("%Y-%m-%d")

    df = get_predictions_for_day(user_id, date)
    summary = get_daily_summary(user_id, date)
    alerts_df = get_alerts_for_day(user_id, date)

    if df.empty:
        return {
            "date":        date,
            "summary":     summary,
            "has_data":    False,
            "charts":      {},
            "alerts":      [],
        }

    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["hour"]      = df["timestamp"].dt.hour
    df["minute"]    = df["timestamp"].dt.minute
    df["time_str"]  = df["timestamp"].dt.strftime("%H:%M")
    conf_col = "final_confidence" if "final_confidence" in df.columns else "confidence"

    # ---- Chart 1: Area chart — stress timeline (hour by hour) ----
    hourly = df.groupby("hour").agg(
        stress_count=("label",      "sum"),
        total_count= ("label",      "count"),
        avg_conf=    (conf_col, "mean"),
    ).reset_index()
    hourly["stress_pct"] = (hourly["stress_count"] / hourly["total_count"] * 100).round(1)

    # ---- Chart 2: Bar chart — stress episode durations ----
    episodes = _extract_episodes(df)

    # ---- Chart 3: Line graph — confidence over time ----
    confidence_line = df[["time_str", conf_col, "stress_level"]].copy()
    confidence_line = confidence_line.rename(columns={conf_col: "confidence"})
    confidence_line["confidence_pct"] = (confidence_line["confidence"] * 100).round(1)

    # ---- Chart 4: Heatmap — stress by hour (for weekly view, use date range) ----
    heatmap_row = {
        "date": date,
        "hours": {
            str(h): round(
                df[df["hour"] == h]["label"].mean() * 100
                if not df[df["hour"] == h].empty else 0.0, 1
            )
            for h in range(24)
        }
    }

    # ---- Chart 5: Pie chart — stressed vs calm ----
    stressed_count    = int(df["label"].sum())
    non_stressed_count = len(df) - stressed_count
    pie_data = {
        "labels":  ["Stressed", "Calm"],
        "values":  [stressed_count, non_stressed_count],
        "colors":  ["#e74c3c", "#2ecc71"],
    }

    return {
        "date":     date,
        "summary":  summary,
        "has_data": True,
        "charts": {
            "area":       hourly.to_dict("records"),
            "episodes":   episodes,
            "confidence": confidence_line.to_dict("records"),
            "heatmap":    heatmap_row,
            "pie":        pie_data,
        },
        "alerts": alerts_df.to_dict("records") if not alerts_df.empty else [],
    }


def _extract_episodes(df) -> List[Dict]:
    """
    Identify consecutive stressed windows as single episodes.
    Returns list of episode dicts: start, end, duration_minutes, peak_confidence.
    """
    import pandas as pd
    episodes = []
    in_episode  = False
    ep_start    = None
    ep_rows     = []

    conf_col = "final_confidence" if "final_confidence" in df.columns else "confidence"
    for _, row in df.iterrows():
        if row["label"] == 1:
            if not in_episode:
                in_episode = True
                ep_start   = row["timestamp"]
                ep_rows    = []
            ep_rows.append(row[conf_col])
        else:
            if in_episode:
                duration_min = (row["timestamp"] - ep_start).total_seconds() / 60
                episodes.append({
                    "start":            str(ep_start),
                    "end":              str(row["timestamp"]),
                    "duration_minutes": round(duration_min, 1),
                    "peak_confidence":  round(max(ep_rows), 3),
                    "avg_confidence":   round(sum(ep_rows) / len(ep_rows), 3),
                })
                in_episode = False
                ep_rows    = []

    # Close episode if still active at end of data
    if in_episode and ep_rows:
        last_time    = df["timestamp"].iloc[-1]
        duration_min = (last_time - ep_start).total_seconds() / 60
        episodes.append({
            "start":            str(ep_start),
            "end":              str(last_time),
            "duration_minutes": round(duration_min, 1),
            "peak_confidence":  round(max(ep_rows), 3),
            "avg_confidence":   round(sum(ep_rows) / len(ep_rows), 3),
        })

    return episodes


# =============================================================
# WEEKLY / MONTHLY TREND BUILDER
# Powers trend charts on Streamlit Page 3
# =============================================================

def build_weekly_trend(user_id: int, end_date: str = None) -> Dict:
    """
    Build 7-day stress trend data for Page 3.

    Returns:
        Dict with daily stress % for each of the last 7 days
    """
    import pandas as pd
    from database.db_queries import get_predictions_date_range

    if end_date is None:
        end_dt = datetime.now()
    else:
        end_dt = datetime.strptime(end_date, "%Y-%m-%d")

    start_dt = end_dt - timedelta(days=6)

    df = get_predictions_date_range(
        user_id,
        start=start_dt.strftime("%Y-%m-%d 00:00:00"),
        end=  end_dt.strftime(  "%Y-%m-%d 23:59:59"),
    )
    conf_col = "final_confidence" if (not df.empty and "final_confidence" in df.columns) else "confidence"

    # Build one row per day
    days = []
    for i in range(7):
        day     = start_dt + timedelta(days=i)
        day_str = day.strftime("%Y-%m-%d")
        day_df  = df[df["timestamp"].str.startswith(day_str)] \
            if not df.empty else df

        if day_df.empty:
            days.append({
                "date":        day_str,
                "day_label":   day.strftime("%a %d"),
                "stress_pct":  0.0,
                "avg_conf":    0.0,
                "total_windows": 0,
            })
        else:
            days.append({
                "date":          day_str,
                "day_label":     day.strftime("%a %d"),
                "stress_pct":    round(day_df["label"].mean() * 100, 1),
                "avg_conf":      round(day_df[conf_col].mean(), 3),
                "total_windows": len(day_df),
            })

    return {
        "start_date": start_dt.strftime("%Y-%m-%d"),
        "end_date":   end_dt.strftime("%Y-%m-%d"),
        "days":       days,
        "avg_stress_pct": round(
            sum(d["stress_pct"] for d in days) / max(len(days), 1), 1
        ),
    }


def build_monthly_trend(user_id: int, year: int = None, month: int = None) -> Dict:
    """
    Build monthly stress trend — one data point per day of the month.
    """
    import pandas as pd
    from database.db_queries import get_predictions_date_range
    import calendar

    now = datetime.now()
    if year  is None: year  = now.year
    if month is None: month = now.month

    days_in_month = calendar.monthrange(year, month)[1]
    start = f"{year}-{month:02d}-01 00:00:00"
    end   = f"{year}-{month:02d}-{days_in_month:02d} 23:59:59"

    df = get_predictions_date_range(user_id, start=start, end=end)
    conf_col = "final_confidence" if (not df.empty and "final_confidence" in df.columns) else "confidence"

    days = []
    for d in range(1, days_in_month + 1):
        day_str = f"{year}-{month:02d}-{d:02d}"
        day_df  = df[df["timestamp"].str.startswith(day_str)] \
            if not df.empty else df

        days.append({
            "date":       day_str,
            "day":        d,
            "stress_pct": round(day_df["label"].mean() * 100, 1) if not day_df.empty else 0.0,
            "avg_conf":   round(day_df[conf_col].mean(), 3)       if not day_df.empty else 0.0,
        })

    return {
        "year":  year,
        "month": month,
        "days":  days,
        "peak_stress_day": max(days, key=lambda d: d["stress_pct"])["date"],
        "avg_stress_pct":  round(
            sum(d["stress_pct"] for d in days) / max(len(days), 1), 1
        ),
    }


# =============================================================
# SESSION COMPARISON — real-time vs historical (Page 3)
# =============================================================

def compare_sessions(user_id: int, session_id: int) -> Dict:
    """
    Run fresh historical analysis on a past session and compare
    it against the original real-time predictions stored in DB.
    """
    from model.predict import HistoricalPredictor
    import pandas as pd

    predictor = HistoricalPredictor(user_id=user_id)

    try:
        comparison = predictor.compare_with_realtime(session_id)
    except Exception as e:
        logger.error(f"Session comparison failed: {e}")
        return {"error": str(e)}

    return comparison


# =============================================================
# HEATMAP DATA BUILDER (7-day × 24-hour grid for Page 2)
# =============================================================

def build_stress_heatmap(user_id: int, days: int = 7) -> Dict:
    """
    Build a (days × 24) stress intensity grid for the heatmap chart.

    Returns:
        Dict with x (hours), y (dates), z (stress% matrix)
    """
    import pandas as pd
    from database.db_queries import get_predictions_date_range

    end_dt   = datetime.now()
    start_dt = end_dt - timedelta(days=days - 1)

    df = get_predictions_date_range(
        user_id,
        start=start_dt.strftime("%Y-%m-%d 00:00:00"),
        end=  end_dt.strftime(  "%Y-%m-%d 23:59:59"),
    )

    date_labels = [
        (start_dt + timedelta(days=i)).strftime("%Y-%m-%d")
        for i in range(days)
    ]
    hour_labels = [f"{h:02d}:00" for h in range(24)]
    z_matrix    = [[0.0] * 24 for _ in range(days)]

    if not df.empty:
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df["date_str"]  = df["timestamp"].dt.strftime("%Y-%m-%d")
        df["hour"]      = df["timestamp"].dt.hour

        for d_idx, date_str in enumerate(date_labels):
            for h in range(24):
                cell_df = df[(df["date_str"] == date_str) & (df["hour"] == h)]
                if not cell_df.empty:
                    z_matrix[d_idx][h] = round(cell_df["label"].mean() * 100, 1)

    return {
        "x":      hour_labels,    # 24 hours
        "y":      date_labels,    # N days
        "z":      z_matrix,       # (days × 24) stress % grid
        "days":   days,
    }


# =============================================================
# SELF-TEST
# =============================================================

if __name__ == "__main__":
    import ast
    from database.db_setup import create_tables
    from database.db_queries import create_user, start_session, end_session

    print("Checking historical_analysis.py structure...")
    with open(__file__) as f:
        source = f.read()

    tree      = ast.parse(source)
    functions = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]

    required = [
        "build_daily_report", "_extract_episodes",
        "build_weekly_trend", "build_monthly_trend",
        "compare_sessions",   "build_stress_heatmap",
    ]
    for fn in required:
        assert fn in functions, f"Missing: {fn}"
        print(f"  Function: {fn}")

    # Test with empty DB
    print("\nTesting with empty database...")
    create_tables()
    uid = create_user("hist_test_user")

    report = build_daily_report(uid, date="2026-03-16")
    assert report["has_data"] == False
    assert report["summary"]["total_windows"] == 0
    print("  build_daily_report: empty data handled gracefully")

    weekly = build_weekly_trend(uid)
    assert len(weekly["days"]) == 7
    assert all(d["stress_pct"] == 0.0 for d in weekly["days"])
    print("  build_weekly_trend: 7 days returned, all zeros")

    heatmap = build_stress_heatmap(uid, days=7)
    assert len(heatmap["x"]) == 24, "Should have 24 hour labels"
    assert len(heatmap["y"]) == 7,  "Should have 7 day labels"
    assert len(heatmap["z"]) == 7,  "Should have 7 rows in z matrix"
    assert len(heatmap["z"][0]) == 24, "Each row should have 24 values"
    print("  build_stress_heatmap: (7×24) grid structure correct")

    # Test episode extraction with mock data
    import pandas as pd
    mock_df = pd.DataFrame({
        "timestamp": pd.date_range("2026-03-16 10:00", periods=10, freq="5s"),
        "label":     [0, 0, 1, 1, 1, 0, 0, 1, 1, 0],
        "confidence":[0.3,0.4,0.8,0.85,0.9,0.3,0.2,0.75,0.8,0.4],
        "stress_level":["calm","calm","stress","stress","stress",
                        "calm","calm","stress","stress","calm"],
    })
    episodes = _extract_episodes(mock_df)
    assert len(episodes) == 2, f"Expected 2 episodes, got {len(episodes)}"
    assert episodes[0]["peak_confidence"] == 0.9
    print(f"  _extract_episodes: {len(episodes)} episodes detected correctly")

    monthly = build_monthly_trend(uid, year=2026, month=3)
    assert monthly["year"]  == 2026
    assert monthly["month"] == 3
    assert len(monthly["days"]) == 31
    print("  build_monthly_trend: March 2026 = 31 days")

    print("\nHISTORICAL_ANALYSIS CHECKS PASSED")