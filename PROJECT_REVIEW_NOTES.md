# Project Review Notes

## Dataset Count

The active project currently uses **one raw dataset**:

- `data/raw/unified_stress_dataset.csv`

That CSV contains 10,000 rows, 16 feature columns, and one label column. The labels are balanced: 5,000 calm samples and 5,000 stress samples.

The project also creates derived data:

- `data/processed/X_windows.npy`
- `data/processed/y_windows.npy`
- `data/processed/scaler.pkl`
- SQLite table `dataset_records`

These are processed or stored versions of the same unified dataset, not separate datasets.

## Active Model Pipeline

The runtime inference path uses uploaded model files from `model/saved/`:

- `advanced_stress_lstm.h5` for Keras LSTM inference
- `lstm_scaler.joblib` for feature normalization
- `lstm_features.joblib` for feature order
- `eye_generic.joblib`, `mouse_generic.joblib`, and `default_user.joblib` for Isolation Forest anomaly detection

The live pipeline collects keyboard, mouse, and eye features every 5 seconds, stores summarized rows in SQLite, builds 5-step windows, and writes final predictions to `stress_predictions`.

## Review Warning

`model/train.py` is a PyTorch training pipeline, while `model/predict.py` uses an uploaded Keras `.h5` model for inference. If asked in review, explain that the running demo uses the uploaded Keras LSTM plus Isolation Forest models. The PyTorch training code is an experimental/training path and is not the source of the current `.h5` runtime model.

## Proposed Desktop Application Design

The planned desktop version of the system is a privacy-focused stress monitoring application that runs quietly in the background while the user works.

When a new user starts the application, the system begins with a personalized data collection phase. During this phase, it collects behavioral signals such as keyboard activity, mouse movement, and eye-tracking features when a webcam is available. The system stores only processed feature summaries, not raw keystrokes, raw mouse paths, screenshots, video, or other sensitive raw data.

Each user has an independent local dataset stored in SQLite. User sessions, sensor feature batches, model predictions, and alerts are linked to a user ID so that one user's behavioral baseline does not mix with another user's data. The dataset is continuously updated as the user completes more sessions, allowing the system to support personalization over time.

For real-time monitoring, the application combines a trained LSTM model with Isolation Forest anomaly detection. The LSTM analyzes short time windows of behavioral features, while the Isolation Forest compares the user's current behavior against normal or personalized baseline patterns. The final output is shown as a stress percentage score.

If the stress percentage crosses the configured threshold, the system triggers a desktop notification. The notification clearly includes:

- A stress alert message
- The current stress percentage
- A short coping suggestion or reminder

The application can run as a lightweight background service or system tray application through `desktop_app.py`, so it does not interrupt the user's workflow. The dashboard can still be opened when the user wants to view reports, but the core collection, prediction, and alerting pipeline can continue running in the background.

This design supports the main review goals: local storage, user-specific data, continuous monitoring, efficient processing, and privacy-preserving feature collection.

Run the background version with:

```powershell
python desktop_app.py --user default_user
```

Run it without the tray menu, useful during testing, with:

```powershell
python desktop_app.py --no-tray --disable-eye
```

## Fresh Clone Behavior

The local SQLite database is not pushed to GitHub. When another user clones or downloads the project, `database/stress_monitor.db` is created again on their machine during first run.

User-specific personalized models such as `model/saved/1_isolation_forest.joblib` are also not pushed. This prevents a new user's first account from accidentally loading another person's personalized baseline.

Files that are safe to keep in GitHub:

- `data/raw/unified_stress_dataset.csv`
- generic/base model files in `model/saved/`
- source code and configuration files

Files that should stay local only:

- `database/*.db`
- `database/*.db-wal`
- `database/*.db-shm`
- `data/processed/`
- `model/saved/[0-9]*_isolation_forest.joblib`
