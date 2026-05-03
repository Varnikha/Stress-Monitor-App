# =============================================================
# app.py — Streamlit Dashboard for Real-Time Stress Monitor
# 5 Pages: Live Monitor | Daily Report | Historical | Dataset & Model | Settings
#
# CRITICAL: All background threads are started ONCE via session_state.
# Streamlit re-runs this script on every interaction — we guard
# against duplicate thread spawning with session_state checks.
# =============================================================

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta
import time
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))

# ---- Page config (must be first Streamlit call) ----
st.set_page_config(
    page_title="Stress Monitor",
    page_icon="None",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---- Custom CSS ----
st.markdown("""
<style>
    /* Main theme */
    :root {
        --stress-red:    #e74c3c;
        --mild-yellow:   #f39c12;
        --calm-green:    #2ecc71;
        --bg-dark:       #0f1117;
        --card-bg:       #1a1d27;
        --text-primary:  #eaeaea;
        --text-muted:    #8b8fa8;
        --accent:        #7c6af7;
    }
    /* Metric cards */
    .metric-card {
        background: #1a1d27;
        border-radius: 12px;
        padding: 1.2rem 1.5rem;
        border: 1px solid #2a2d3e;
        text-align: center;
    }
    .metric-value {
        font-size: 2rem;
        font-weight: 700;
        margin: 0;
    }
    .metric-label {
        font-size: 0.78rem;
        color: #8b8fa8;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        margin: 0;
    }
    /* Stress indicator badge */
    .stress-badge {
        display: inline-block;
        padding: 0.4rem 1.2rem;
        border-radius: 999px;
        font-weight: 700;
        font-size: 1.1rem;
        letter-spacing: 0.05em;
    }
    .badge-calm   { background: #1a3d2b; color: #2ecc71; }
    .badge-mild   { background: #3d2e0f; color: #f39c12; }
    .badge-stress { background: #3d1212; color: #e74c3c; }
    /* Section headers */
    .section-header {
        font-size: 0.75rem;
        font-weight: 600;
        color: #8b8fa8;
        text-transform: uppercase;
        letter-spacing: 0.12em;
        margin-bottom: 0.5rem;
    }
    /* Hide Streamlit default elements */
    #MainMenu {visibility: hidden;}
    footer     {visibility: hidden;}
    /* Sidebar */
    .css-1d391kg { background: #12141f; }
</style>
""", unsafe_allow_html=True)


# =============================================================
# SESSION STATE INIT — run once per browser session
# =============================================================

def init_session_state():
    defaults = {
        "user_id":         1,
        "username":        "User",
        "alert_threshold": 0.70,
        "enable_keyboard": True,
        "enable_mouse":    True,
        "enable_eye":      True,
        "current_page":    "Live Monitor",
        "last_refresh":    time.time(),
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


init_session_state()


# =============================================================
# DATABASE SETUP (first run)
# =============================================================

@st.cache_resource
def setup_database():
    """Initialize DB once per app lifecycle."""
    from database.db_setup import create_tables
    from database.db_queries import create_user
    create_tables()
    uid = create_user("default_user")
    return uid


user_id = setup_database()
st.session_state["user_id"] = user_id


# =============================================================
# SIDEBAR — Navigation + Quick Status
# =============================================================

with st.sidebar:
    st.markdown("### Stress Monitor")
    st.markdown("---")

    page = st.radio(
        "Navigate",
        ["Live Monitor", "Daily Report",
<<<<<<< HEAD
         "Historical Analysis", "Dataset & Model", "Settings"],
=======
         "Historical Analysis", "Settings"],
>>>>>>> ae1a6f1 (Fix streaming port fallback, model load, prediction mappings, DB feature mapping, and tests)
        label_visibility="collapsed",
    )

    st.markdown("---")

    # Quick status widget in sidebar
    if f"session_mgr_{user_id}" in st.session_state:
        mgr = st.session_state[f"session_mgr_{user_id}"]
        if mgr.is_running:
            snap = mgr.latest_prediction
            level = snap.get("stress_level", "calm")
            conf  = snap.get("confidence",   0.0)
            color = {"calm": "OK", "mild": "WARNING", "stress": "CRITICAL"}.get(level, "-")
            st.markdown(f"**Status:** {color} {level.upper()}")
            st.markdown(f"**Confidence:** {conf:.0%}")
            dur = mgr.session_duration_seconds
            st.markdown(f"**Duration:** {int(dur//60)}m {int(dur%60)}s")
        else:
            st.markdown("**Status:** Idle")
    else:
        st.markdown("**Status:** No session")

    st.markdown("---")
    st.caption(f"User: {st.session_state['username']}")


# =============================================================
# PAGE 1 — LIVE MONITOR
# =============================================================

if "Live Monitor" in page:
    st.title("Live Monitor")

    col_start, col_stop, col_mode = st.columns([1, 1, 2])

    with col_start:
        if st.button("Start Session", type="primary", use_container_width=True):
            from analysis.realtime_analysis import get_or_create_session
            get_or_create_session(
                user_id=       user_id,
                mode=          "monitor",
                threshold=     st.session_state["alert_threshold"],
                enable_keyboard=st.session_state["enable_keyboard"],
                enable_mouse=st.session_state["enable_mouse"],
                enable_eye=st.session_state["enable_eye"],
                session_state= st.session_state,
            )
            st.success("Session started!")

    with col_stop:
        if st.button("Stop Session", use_container_width=True):
            from analysis.realtime_analysis import stop_session
            stop_session(user_id, st.session_state)
            st.info("Session stopped.")

    with col_mode:
        if st.button("Baseline Mode", use_container_width=True,
                     help="Collect your normal behaviour — run before Monitor mode"):
            from analysis.realtime_analysis import get_or_create_session
            get_or_create_session(
                user_id=user_id,
                mode="baseline",
                enable_keyboard=st.session_state["enable_keyboard"],
                enable_mouse=st.session_state["enable_mouse"],
                enable_eye=st.session_state["enable_eye"],
                session_state=st.session_state,
            )
            st.info("Baseline session started — just use your computer normally.")

    st.markdown("---")

    # ---- Get live snapshot ----
    from analysis.realtime_analysis import get_live_snapshot
    snap = get_live_snapshot(user_id, st.session_state)

    is_running  = snap["is_running"]
    stress_level = snap["stress_level"]
    confidence   = snap["confidence"]
    duration_s   = snap["duration_s"]
    kb_data      = snap["keyboard"]
    ms_data      = snap["mouse"]
    ey_data      = snap["eye"]

    # ---- Stress Level Banner ----
    badge_class = f"badge-{stress_level}"
    badge_label = stress_level.upper()
    conf_pct    = f"{confidence:.0%}"

    st.markdown(
        f"""
        <div style="text-align:center; padding: 1.5rem 0;">
            <span class="stress-badge {badge_class}">{badge_label}</span>
            <p style="color:#8b8fa8; margin-top:0.5rem; font-size:0.9rem;">
                Model confidence: <strong>{conf_pct}</strong>
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ---- Top metric cards ----
    m1, m2, m3, m4 = st.columns(4)

    dur_str = f"{int(duration_s//60)}m {int(duration_s%60)}s"
    st.markdown(f"""
    <div style="display:grid; grid-template-columns:repeat(4,1fr); gap:12px; margin-bottom:1.5rem;">
        <div class="metric-card">
            <p class="metric-value">{dur_str}</p>
            <p class="metric-label">Session Duration</p>
        </div>
        <div class="metric-card">
            <p class="metric-value" style="color:{'#e74c3c' if stress_level=='stress' else '#2ecc71'}">
                {conf_pct}
            </p>
            <p class="metric-label">Stress Confidence</p>
        </div>
        <div class="metric-card">
            <p class="metric-value">{kb_data.get('avg_wpm', 0):.0f}</p>
            <p class="metric-label">Typing WPM</p>
        </div>
        <div class="metric-card">
            <p class="metric-value">{ey_data.get('blink_rate_per_min', 0):.0f}</p>
            <p class="metric-label">Blinks / Min</p>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ---- Sensor detail panels ----
    kb_col, ms_col, ey_col = st.columns(3)

    with kb_col:
        st.markdown("##### Keyboard")
        if kb_data:
            st.metric("WPM",           f"{kb_data.get('avg_wpm', 0):.1f}")
            st.metric("Key Hold (ms)", f"{kb_data.get('avg_key_hold_ms', 0):.0f}")
            st.metric("Backspace Rate",f"{kb_data.get('backspace_rate', 0):.1f}%")
            st.metric("Burst Score",   f"{kb_data.get('burst_typing_score', 0):.2f}")
        else:
            st.info("Waiting for keyboard data...")

    with ms_col:
        st.markdown("##### Mouse")
        if ms_data:
            st.metric("Cursor Speed",  f"{ms_data.get('avg_cursor_speed_px', 0):.0f} px/s")
            st.metric("Click Rate",    f"{ms_data.get('click_frequency_per_min', 0):.1f}/min")
            st.metric("Jitter Score",  f"{ms_data.get('movement_jitter_score', 0):.2f}")
            st.metric("Idle Time",     f"{ms_data.get('idle_time_sec', 0):.1f}s")
        else:
            st.info("Waiting for mouse data...")

    with ey_col:
        st.markdown("##### Eye")
        if ey_data:
            st.metric("Blink Rate",    f"{ey_data.get('blink_rate_per_min', 0):.0f}/min")
            st.metric("Blink Duration",f"{ey_data.get('avg_blink_duration_ms', 0):.0f} ms")
            st.metric("Gaze Stability",f"{ey_data.get('gaze_fixation_stability', 0):.2f}")
            st.metric("Eye Openness",  f"{ey_data.get('eye_openness_ratio', 0):.3f}")
        else:
            st.info("Webcam not available or warming up...")

    # ---- Auto-refresh ----
    if is_running:
        time.sleep(2)
        st.rerun()


# =============================================================
# PAGE 2 — DAILY REPORT
# =============================================================

elif "Daily Report" in page:
    st.title("Daily Stress Report")

    date_col, _ = st.columns([2, 5])
    with date_col:
        report_date = st.date_input(
            "Select date",
            value=datetime.now().date(),
            max_value=datetime.now().date(),
        )

    from analysis.historical_analysis import build_daily_report, build_stress_heatmap
    report = build_daily_report(user_id, date=str(report_date))
    summary = report["summary"]

    if not report["has_data"]:
        st.info(f"No data recorded for {report_date}. Start a monitoring session first.")
    else:
        # ---- Summary metric cards ----
        st.markdown("#### Summary")
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Total Windows",     summary["total_windows"])
        c2.metric("Stress Windows",    summary["stress_windows"])
        c3.metric("Stress %",          f"{summary['stress_pct']}%")
        c4.metric("Avg Confidence",    f"{summary['avg_confidence']:.0%}")
        c5.metric("Peak Stress Time",  summary["peak_stress_hour"])

        charts = report["charts"]
        st.markdown("---")

        # ---- Chart 1: Area chart — hourly stress timeline ----
        st.markdown("#### Stress Timeline (Hour by Hour)")
        area_df = pd.DataFrame(charts["area"])
        if not area_df.empty:
            fig_area = go.Figure()
            fig_area.add_trace(go.Scatter(
                x=area_df["hour"], y=area_df["stress_pct"],
                fill="tozeroy",
                line=dict(color="#e74c3c", width=2),
                fillcolor="rgba(231,76,60,0.2)",
                name="Stress %",
                hovertemplate="Hour %{x}:00 — %{y:.1f}% stressed<extra></extra>",
            ))
            fig_area.update_layout(
                xaxis_title="Hour of Day", yaxis_title="Stress %",
                yaxis=dict(range=[0, 100]),
                xaxis=dict(tickmode="linear", dtick=2),
                template="plotly_dark", height=300,
                margin=dict(t=20, b=40),
            )
            st.plotly_chart(fig_area, use_container_width=True)

        col_bar, col_pie = st.columns(2)

        # ---- Chart 2: Bar chart — episode durations ----
        with col_bar:
            st.markdown("#### Stress Episodes")
            episodes = charts.get("episodes", [])
            if episodes:
                ep_df = pd.DataFrame(episodes)
                fig_bar = px.bar(
                    ep_df, x=ep_df.index + 1, y="duration_minutes",
                    color="peak_confidence",
                    color_continuous_scale=["#2ecc71", "#f39c12", "#e74c3c"],
                    labels={"x": "Episode #", "duration_minutes": "Duration (min)"},
                    template="plotly_dark", height=300,
                )
                fig_bar.update_coloraxes(showscale=False)
                fig_bar.update_layout(margin=dict(t=20))
                st.plotly_chart(fig_bar, use_container_width=True)
            else:
                st.success("No stress episodes recorded today.")

        # ---- Chart 5: Pie chart — stressed vs calm ----
        with col_pie:
            st.markdown("#### Stress vs Calm")
            pie = charts["pie"]
            fig_pie = go.Figure(go.Pie(
                labels=pie["labels"], values=pie["values"],
                marker_colors=pie["colors"],
                hole=0.5,
                textinfo="label+percent",
                hovertemplate="%{label}: %{value} windows<extra></extra>",
            ))
            fig_pie.update_layout(
                template="plotly_dark", height=300,
                showlegend=False, margin=dict(t=20),
            )
            st.plotly_chart(fig_pie, use_container_width=True)

        # ---- Chart 3: Line graph — confidence over time ----
        st.markdown("#### Model Confidence Over Time")
        conf_df = pd.DataFrame(charts["confidence"])
        if not conf_df.empty:
            fig_line = go.Figure()
            fig_line.add_trace(go.Scatter(
                x=conf_df["time_str"], y=conf_df["confidence_pct"],
                mode="lines",
                line=dict(color="#7c6af7", width=1.5),
                name="Confidence %",
                hovertemplate="%{x} — %{y:.1f}%<extra></extra>",
            ))
            # Threshold line
            fig_line.add_hline(
                y=st.session_state["alert_threshold"] * 100,
                line_dash="dash", line_color="#e74c3c",
                annotation_text=f"Alert threshold ({st.session_state['alert_threshold']:.0%})",
            )
            fig_line.update_layout(
                xaxis_title="Time", yaxis_title="Confidence %",
                yaxis=dict(range=[0, 100]),
                template="plotly_dark", height=280,
                margin=dict(t=20),
            )
            st.plotly_chart(fig_line, use_container_width=True)

        # ---- Chart 4: Heatmap (7-day) ----
        st.markdown("#### 7-Day Stress Heatmap")
        heatmap = build_stress_heatmap(user_id, days=7)
        fig_heat = go.Figure(go.Heatmap(
            x=heatmap["x"], y=heatmap["y"], z=heatmap["z"],
            colorscale=[[0,"#1a3d2b"],[0.5,"#f39c12"],[1,"#e74c3c"]],
            zmin=0, zmax=100,
            hovertemplate="Date: %{y}<br>Hour: %{x}<br>Stress: %{z:.0f}%<extra></extra>",
        ))
        fig_heat.update_layout(
            xaxis_title="Hour", yaxis_title="Date",
            template="plotly_dark", height=280,
            margin=dict(t=20),
        )
        st.plotly_chart(fig_heat, use_container_width=True)


# =============================================================
# PAGE 3 — HISTORICAL ANALYSIS
# =============================================================

elif "Historical" in page:
    st.title("Historical Analysis")

    from analysis.historical_analysis import (
        build_weekly_trend, build_monthly_trend, compare_sessions
    )
    from database.db_queries import get_all_sessions

    tab1, tab2, tab3 = st.tabs(["Weekly Trend", "Monthly Trend", "Session Replay"])

    with tab1:
        st.markdown("#### 7-Day Stress Trend")
        weekly = build_weekly_trend(user_id)
        if weekly["days"]:
            wdf = pd.DataFrame(weekly["days"])
            fig_w = px.bar(
                wdf, x="day_label", y="stress_pct",
                color="stress_pct",
                color_continuous_scale=["#2ecc71","#f39c12","#e74c3c"],
                labels={"day_label":"Day","stress_pct":"Stress %"},
                template="plotly_dark", height=350,
            )
            fig_w.update_coloraxes(showscale=False)
            fig_w.update_layout(margin=dict(t=20))
            st.plotly_chart(fig_w, use_container_width=True)
            st.metric("7-Day Avg Stress", f"{weekly['avg_stress_pct']}%")
        else:
            st.info("No data available yet.")

    with tab2:
        st.markdown("#### Monthly Stress Overview")
        m_col1, m_col2 = st.columns(2)
        with m_col1:
            sel_year  = st.selectbox("Year",  [2025, 2026], index=1)
        with m_col2:
            sel_month = st.selectbox("Month", list(range(1, 13)),
                                     index=datetime.now().month - 1)

        monthly = build_monthly_trend(user_id, year=sel_year, month=sel_month)
        mdf = pd.DataFrame(monthly["days"])
        fig_m = px.line(
            mdf, x="day", y="stress_pct",
            labels={"day":"Day of Month","stress_pct":"Stress %"},
            template="plotly_dark", height=350,
            color_discrete_sequence=["#7c6af7"],
        )
        fig_m.add_hline(y=monthly["avg_stress_pct"],
                        line_dash="dash", line_color="#f39c12",
                        annotation_text="Monthly avg")
        fig_m.update_layout(margin=dict(t=20))
        st.plotly_chart(fig_m, use_container_width=True)

        st.metric("Monthly Avg Stress",  f"{monthly['avg_stress_pct']}%")
        st.metric("Peak Stress Day",     monthly["peak_stress_day"])

    with tab3:
        st.markdown("#### Session Replay & Comparison")
        sessions_df = get_all_sessions(user_id)
        if sessions_df.empty:
            st.info("No past sessions found.")
        else:
            sel_session = st.selectbox(
                "Select session to replay",
                sessions_df["session_id"].tolist(),
                format_func=lambda sid: (
                    f"Session {sid} — "
                    + str(sessions_df[sessions_df['session_id']==sid]['start_time'].values[0])[:16]
                ),
            )
            if st.button("Run Historical Analysis", type="primary"):
                with st.spinner("Re-analysing session..."):
                    try:
                        result = compare_sessions(user_id, sel_session)
                        if "error" in result:
                            st.error(result["error"])
                        else:
                            c1, c2, c3 = st.columns(3)
                            c1.metric("Real-time Stress %",   f"{result['realtime_stress_pct']}%")
                            c2.metric("Historical Stress %",  f"{result['historical_stress_pct']}%")
                            c3.metric("Agreement",            f"{result['agreement_pct']}%")

                            # Side-by-side comparison chart
                            rt_df   = pd.DataFrame(result["realtime_predictions"])
                            hist_df = pd.DataFrame(result["historical_predictions"])
                            if not rt_df.empty and not hist_df.empty:
                                fig_cmp = go.Figure()
                                fig_cmp.add_trace(go.Scatter(
                                    y=rt_df["confidence"], name="Real-time",
                                    line=dict(color="#7c6af7", width=1.5)
                                ))
                                fig_cmp.add_trace(go.Scatter(
                                    y=hist_df["confidence"], name="Historical",
                                    line=dict(color="#2ecc71", width=1.5, dash="dot")
                                ))
                                fig_cmp.update_layout(
                                    title="Real-time vs Historical Confidence",
                                    template="plotly_dark", height=300,
                                    yaxis_title="Confidence", margin=dict(t=40),
                                )
                                st.plotly_chart(fig_cmp, use_container_width=True)
                    except Exception as e:
                        st.error(f"Analysis failed: {e}. Make sure the model is trained first.")


# =============================================================
# PAGE 4 — DATASET & MODEL INFO
# =============================================================

elif "Dataset" in page:
    st.title("Dataset & Model Info")

    from model.personalize import get_personalization_status
<<<<<<< HEAD
    from database.db_queries import (
        get_session_count, get_dataset_stats,
        get_table_schema, get_dataset_preview,
        get_realtime_storage_summary, get_recent_realtime_rows,
    )
    from config import (LSTM_MODEL_PATH, LSTM_SCALER_PATH, LSTM_FEATURES_PATH,
                        EYE_MODEL_PATH, MOUSE_MODEL_PATH, DEFAULT_USER_MODEL,
                        UNIFIED_DATASET_PATH, DB_PATH)
=======
    from database.db_queries import get_session_count, get_dataset_stats
    from config import (LSTM_MODEL_PATH, LSTM_SCALER_PATH, LSTM_FEATURES_PATH,
                        EYE_MODEL_PATH, MOUSE_MODEL_PATH, DEFAULT_USER_MODEL,
                        UNIFIED_DATASET_PATH)
>>>>>>> ae1a6f1 (Fix streaming port fallback, model load, prediction mappings, DB feature mapping, and tests)

    status = get_personalization_status(user_id)

    # ---- Model status cards ----
    st.markdown("#### Model Status")
    s1, s2, s3 = st.columns(3)
    s1.metric("Sessions Collected",  status["session_count"])
    s2.metric("Sessions Needed",     status["sessions_needed"])
    s3.metric("Model Version",
              "Personalized" if status["is_personalized"] else "Base")

    st.markdown(f"**Personalization Progress:** {status['progress_pct']}%")
    st.progress(status["progress_pct"] / 100)
    p1, p2, p3 = st.columns(3)
    p1.metric("Session Progress", f"{status['session_progress_pct']}%")
    p2.metric("Window Progress",  f"{status['window_progress_pct']}%")
    p3.metric("Effective Windows",
              f"{status['effective_windows']}/{status['windows_needed']}")

    w1, w2 = st.columns(2)
    w1.metric("Mouse Windows", status["mouse_windows"])
    w2.metric("Eye Windows",   status["eye_windows"])

    st.caption(
        "Effective windows = min(Mouse windows, Eye windows). "
        "Personalization needs both streams."
    )
    if not status["eligible"]:
        st.info(f"{status['reason']}")
    else:
        st.success("You are eligible for personalization!")
        if st.button("Run Personalization Now", type="primary"):
            with st.spinner("Fine-tuning model on your data..."):
                from model.personalize import personalize_model
                result = personalize_model(user_id)
                if result["status"] == "success":
                    st.success(f"Done! Trained on {result['n_samples']} windows.")
                else:
                    st.error(f"Failed: {result.get('reason', 'Unknown error')}")

    st.markdown("---")

    # ---- Your model files ----
    st.markdown("#### Your Model Files")
    model_files = [
        ("LSTM model",          LSTM_MODEL_PATH,    "advanced_stress_lstm.h5"),
        ("Feature scaler",      LSTM_SCALER_PATH,   "lstm_scaler.joblib"),
        ("Feature names",       LSTM_FEATURES_PATH, "lstm_features.joblib"),
        ("Eye anomaly model",   EYE_MODEL_PATH,     "eye_generic.joblib"),
        ("Mouse anomaly model", MOUSE_MODEL_PATH,   "mouse_generic.joblib"),
        ("User baseline model", DEFAULT_USER_MODEL, "default_user.joblib"),
    ]
    all_ok = True
    for name, path, desc in model_files:
        exists = path.exists()
        if not exists: all_ok = False
        icon   = "[OK]" if exists else "[MISSING]"
        status_txt = "Loaded" if exists else "Not found — copy to model/saved/"
        st.markdown(f"{icon} **{name}** ({desc}) — {status_txt}")

    if all_ok:
        st.success("All 6 model files found and ready!")
    else:
        st.warning("Some model files are missing. Copy them to model/saved/")

    st.markdown("---")

    # ---- Dataset status ----
    st.markdown("#### Your Dataset")
    ds_stats = get_dataset_stats()
    if UNIFIED_DATASET_PATH.exists():
        st.success("unified_stress_dataset.csv found")
    else:
        st.error("unified_stress_dataset.csv not found — copy to data/raw/")

    if ds_stats["total"] > 0:
        dc1, dc2, dc3 = st.columns(3)
        dc1.metric("Total rows",  f"{ds_stats['total']:,}")
        dc2.metric("Stress rows", f"{ds_stats['stress']:,}")
        dc3.metric("Calm rows",   f"{ds_stats['calm']:,}")
        if ds_stats["imported_at"]:
            st.caption(f"Imported at: {ds_stats['imported_at']}")
<<<<<<< HEAD

        st.markdown("#### SQLite Storage Proof")
        st.code(f"Database file: {DB_PATH}\nTable name: dataset_records", language="text")

        schema = get_table_schema("dataset_records")
        schema_df = pd.DataFrame(schema)
        if not schema_df.empty:
            schema_df = schema_df[["cid", "name", "type", "notnull", "pk"]]
            st.markdown("**dataset_records schema**")
            st.dataframe(schema_df, use_container_width=True, hide_index=True)

        preview = get_dataset_preview(limit=8)
        if not preview.empty:
            st.markdown("**Rows read directly from SQLite**")
            st.dataframe(preview, use_container_width=True, hide_index=True)

        st.caption(
            "The CSV is imported into SQLite once. The app reads dataset rows "
            "from the dataset_records table for analysis and reporting."
        )
    else:
        st.info("Dataset not yet imported. Restart the app with python main.py.")

    st.markdown("---")
    st.markdown("#### Real-Time Storage Proof")
    st.caption(
        "Use this section during review to prove that live user activity is "
        "stored separately from the imported dataset."
    )

    if st.button("Refresh Real-Time Tables", use_container_width=True):
        st.rerun()

    live_summary = get_realtime_storage_summary(user_id=user_id)
    rt_cols = st.columns(4)
    rt_tables = [
        ("Keyboard", "keyboard_data"),
        ("Mouse", "mouse_data"),
        ("Eye", "eye_data"),
        ("Predictions", "stress_predictions"),
    ]
    for col, (label, table) in zip(rt_cols, rt_tables):
        info = live_summary.get(table, {})
        col.metric(label, f"{info.get('total', 0):,}")
        latest = info.get("latest_timestamp") or "No rows yet"
        col.caption(f"Latest: {latest}")

    selected_live_table = st.selectbox(
        "Show recent live SQLite rows",
        ["keyboard_data", "mouse_data", "eye_data", "stress_predictions"],
    )
    recent_live = get_recent_realtime_rows(
        selected_live_table,
        user_id=user_id,
        limit=8,
    )
    if recent_live.empty:
        st.info(
            f"No rows found in {selected_live_table}. Start a live monitoring "
            "session, type/move the mouse, then refresh this section."
        )
    else:
        st.dataframe(recent_live, use_container_width=True, hide_index=True)

    st.caption(
        "Review explanation: dataset_records is the imported training/reference "
        "dataset. keyboard_data, mouse_data, eye_data, and stress_predictions "
        "are runtime tables populated from live user behavior."
    )

=======
    else:
        st.info("Dataset not yet imported. Restart the app with python main.py.")

>>>>>>> ae1a6f1 (Fix streaming port fallback, model load, prediction mappings, DB feature mapping, and tests)

# =============================================================
# PAGE 5 — SETTINGS
# =============================================================

elif "Settings" in page:
    st.title("Settings")

    st.markdown("#### Alert Sensitivity")
    threshold_pct = int(round(st.session_state["alert_threshold"] * 100))
    new_threshold_pct = st.slider(
        "Alert when stress confidence exceeds:",
        min_value=50, max_value=95, step=5,
        value=threshold_pct,
        format="%d%%",
    )
    new_threshold = new_threshold_pct / 100.0
    if new_threshold != st.session_state["alert_threshold"]:
        st.session_state["alert_threshold"] = new_threshold
        # Update live session if running
        mgr_key = f"session_mgr_{user_id}"
        if mgr_key in st.session_state:
            st.session_state[mgr_key].update_threshold(new_threshold)
        st.success(f"Threshold updated to {new_threshold:.0%}")

    st.markdown("---")
    st.markdown("#### Enable / Disable Trackers")
    st.session_state["enable_keyboard"] = st.toggle(
        "Keyboard tracking", value=st.session_state["enable_keyboard"])
    st.session_state["enable_mouse"]    = st.toggle(
        "Mouse tracking",    value=st.session_state["enable_mouse"])
    st.session_state["enable_eye"]      = st.toggle(
        "Eye tracking (webcam)", value=st.session_state["enable_eye"])

    st.markdown("---")
    st.markdown("#### Export Data")
    from database.db_queries import get_all_sessions
    sessions_df = get_all_sessions(user_id)
    if not sessions_df.empty:
        sel_export = st.selectbox(
            "Session to export",
            sessions_df["session_id"].tolist(),
            format_func=lambda sid: f"Session {sid}",
        )
        if st.button("Export Session as CSV"):
            from database.db_queries import export_session_to_csv
            try:
                export_df = export_session_to_csv(sel_export)
                csv = export_df.to_csv(index=False)
                st.download_button(
                    label="Download CSV",
                    data=csv,
                    file_name=f"stress_session_{sel_export}.csv",
                    mime="text/csv",
                )
            except Exception as e:
                st.error(f"Export failed: {e}")
    else:
        st.info("No sessions to export yet.")

    st.markdown("---")
    st.markdown("#### Danger Zone")
    confirm_reset = st.checkbox("I confirm I want to delete all my collected data")
    if st.button("Reset All Personal Data", type="secondary"):
        if not confirm_reset:
            st.warning("Please check the confirmation box before deleting data.")
        else:
            from database.db_setup import get_connection
            with get_connection() as conn:
                for table in ["keyboard_data","mouse_data","eye_data",
                              "stress_predictions","stress_labels","alerts_log","sessions"]:
                    conn.execute(f"DELETE FROM {table} WHERE user_id=?", (user_id,))
                conn.execute("UPDATE users SET session_count=0, is_personalized=0 WHERE user_id=?",
                             (user_id,))
                conn.commit()
            st.success("All personal data cleared.")

    st.markdown("---")
    st.markdown("#### Test Alert")
    if st.button("Send Test Notification"):
        from alerts.alert_manager import send_test_alert
        result = send_test_alert(user_id=user_id, session_id=0)
        if result:
            st.success(f"Test alert sent: \"{result['message'][:60]}...\"")
        else:
<<<<<<< HEAD
            st.warning("Alert sent (check your desktop for notification)")
=======
            st.warning("Alert sent (check your desktop for notification)")
>>>>>>> ae1a6f1 (Fix streaming port fallback, model load, prediction mappings, DB feature mapping, and tests)
