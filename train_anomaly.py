"""
Train Isolation Forest anomaly detection model on synthetic credit-card-like data.
Saves model to models/anomaly_model.pkl
"""
import numpy as np
import joblib
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
import os

os.makedirs("models", exist_ok=True)

np.random.seed(42)

# 30 features: Time, V1-V28, Amount  (matching credit card fraud dataset schema)
N_NORMAL = 5000
N_ANOMALY = 250

# Normal transactions: tight Gaussian clusters
normal = np.random.randn(N_NORMAL, 30)
normal[:, 0] = np.abs(normal[:, 0]) * 50000   # Time (0-172800 range scaled)
normal[:, 29] = np.abs(normal[:, 29]) * 100    # Amount

# Anomalous transactions: wider spread / shifted distributions
anomaly = np.random.randn(N_ANOMALY, 30) * 3.5
anomaly[:, 0] = np.abs(anomaly[:, 0]) * 50000
anomaly[:, 29] = np.abs(anomaly[:, 29]) * 1500 + 500  # high-value outliers

X = np.vstack([normal, anomaly])

scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

model = IsolationForest(
    n_estimators=200,
    contamination=0.05,
    max_samples="auto",
    random_state=42
)
model.fit(X_scaled)

joblib.dump({"model": model, "scaler": scaler}, "models/anomaly_model.pkl")
print("Anomaly model trained and saved to models/anomaly_model.pkl")

# Quick sanity check
scores = model.decision_function(X_scaled)
preds = model.predict(X_scaled)
n_flagged = (preds == -1).sum()
print(f"Flagged {n_flagged} out of {len(X)} samples as anomalies")
