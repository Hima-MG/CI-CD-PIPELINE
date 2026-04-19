import io
import os
import csv
import json
import joblib
import numpy as np
from flask import Flask, request, jsonify, render_template, Response
from utils.database import (
    init_db, save_prediction, save_anomaly, log_event,
    get_recent_predictions, get_recent_anomalies, get_recent_logs, get_stats
)
from utils.gemini import explain_build_failure, explain_anomaly

app = Flask(__name__)

# ---------------------------------------------------------------------------
# Model loading
# ---------------------------------------------------------------------------
_xgb_model = joblib.load("models/model.pkl")

_anomaly_bundle = joblib.load("models/anomaly_model.pkl")
_iso_model  = _anomaly_bundle["model"]
_iso_scaler = _anomaly_bundle["scaler"]

init_db()

# ---------------------------------------------------------------------------
# Feature lists (must match training order)
# ---------------------------------------------------------------------------
XGB_FEATURES = [
    "LOC_BLANK", "BRANCH_COUNT", "LOC_CODE_AND_COMMENT", "LOC_COMMENTS",
    "CYCLOMATIC_COMPLEXITY", "DESIGN_COMPLEXITY", "ESSENTIAL_COMPLEXITY",
    "LOC_EXECUTABLE", "HALSTEAD_CONTENT", "HALSTEAD_DIFFICULTY",
    "HALSTEAD_EFFORT", "HALSTEAD_ERROR_EST", "HALSTEAD_LENGTH",
    "HALSTEAD_LEVEL", "HALSTEAD_PROG_TIME", "HALSTEAD_VOLUME",
    "NUM_OPERANDS", "NUM_OPERATORS", "NUM_UNIQUE_OPERANDS",
    "NUM_UNIQUE_OPERATORS", "LOC_TOTAL",
]

ANOMALY_FEATURES = ["Time"] + [f"V{i}" for i in range(1, 29)] + ["Amount"]


def _risk_level(prob: float) -> str:
    if prob < 0.3:  return "Low"
    if prob < 0.7:  return "Medium"
    return "High"


def _safe_float(val, default=0.0) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------------------
# UI routes
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")

@app.route("/anomaly-page")
def anomaly_page():
    return render_template("anomaly.html")


# ---------------------------------------------------------------------------
# API: Build failure prediction
# ---------------------------------------------------------------------------
@app.route("/predict", methods=["POST"])
def predict():
    try:
        data = request.get_json(force=True, silent=True) or {}

        if not isinstance(data, dict):
            return jsonify({"error": "Request body must be a JSON object"}), 400

        # Coerce with defaults — frontend pre-fills all fields, but be safe
        features = [_safe_float(data.get(f, 0)) for f in XGB_FEATURES]
        X = np.array([features])

        pred_raw = int(_xgb_model.predict(X)[0])
        prob     = float(_xgb_model.predict_proba(X)[0][1])
        prediction = "Fail" if pred_raw == 1 else "Pass"
        risk       = _risk_level(prob)

        try:
            explanation = explain_build_failure(data, prediction, prob, risk)
        except Exception:
            explanation = "AI explanation temporarily unavailable."

        save_prediction(data, prediction, prob, risk, explanation)
        log_event("predict", f"{prediction} prob={prob:.3f} risk={risk}")

        return jsonify({
            "prediction":        prediction,
            "defect_probability": round(prob, 4),
            "risk_level":        risk,
            "explanation":       explanation,
        })

    except Exception as e:
        log_event("error", f"/predict: {e}")
        return jsonify({"error": str(e)}), 500


# ---------------------------------------------------------------------------
# API: Anomaly detection
# ---------------------------------------------------------------------------
@app.route("/anomaly", methods=["POST"])
def anomaly():
    try:
        data = request.get_json(force=True, silent=True) or {}

        if not isinstance(data, dict):
            return jsonify({"error": "Request body must be a JSON object"}), 400

        features = [_safe_float(data.get(f, 0)) for f in ANOMALY_FEATURES]
        X        = np.array([features])
        X_scaled = _iso_scaler.transform(X)

        pred      = int(_iso_model.predict(X_scaled)[0])
        score     = float(_iso_model.decision_function(X_scaled)[0])
        is_anomaly = pred == -1
        rollback   = is_anomaly

        alert = (
            "ALERT: Anomalous transaction detected. Auto-rollback triggered."
            if is_anomaly else "Transaction is within normal parameters."
        )

        try:
            explanation = explain_anomaly(data, score, is_anomaly, rollback)
        except Exception:
            explanation = "AI explanation temporarily unavailable."

        save_anomaly(data, is_anomaly, score, rollback, explanation)
        log_event("anomaly", f"{'ANOMALY' if is_anomaly else 'normal'} score={score:.4f}")

        return jsonify({
            "anomaly":       is_anomaly,
            "anomaly_score": round(score, 6),
            "rollback":      rollback,
            "alert":         alert,
            "explanation":   explanation,
        })

    except Exception as e:
        log_event("error", f"/anomaly: {e}")
        return jsonify({"error": str(e)}), 500


# ---------------------------------------------------------------------------
# API: Gemini explanation (standalone call from UI)
# ---------------------------------------------------------------------------
@app.route("/gemini-explain", methods=["POST"])
def gemini_explain():
    try:
        data = request.get_json(force=True, silent=True) or {}
        mode = data.get("mode")

        if mode == "predict":
            explanation = explain_build_failure(
                metrics=data.get("metrics", {}),
                prediction=data.get("prediction", "Unknown"),
                probability=_safe_float(data.get("defect_probability", 0)),
                risk_level=data.get("risk_level", "Unknown"),
            )
        elif mode == "anomaly":
            explanation = explain_anomaly(
                transaction_data=data.get("metrics", {}),
                score=_safe_float(data.get("anomaly_score", 0)),
                is_anomaly=bool(data.get("anomaly", False)),
                rollback=bool(data.get("rollback", False)),
            )
        else:
            return jsonify({"error": "Invalid mode. Use 'predict' or 'anomaly'"}), 400

        return jsonify({"explanation": explanation})

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ---------------------------------------------------------------------------
# API: Dashboard stats (powers the charts)
# ---------------------------------------------------------------------------
@app.route("/stats")
def stats():
    try:
        return jsonify(get_stats())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ---------------------------------------------------------------------------
# API: History
# ---------------------------------------------------------------------------
@app.route("/history/predictions")
def history_predictions():
    return jsonify(get_recent_predictions(20))

@app.route("/history/anomalies")
def history_anomalies():
    return jsonify(get_recent_anomalies(20))


# ---------------------------------------------------------------------------
# API: Logs viewer
# ---------------------------------------------------------------------------
@app.route("/logs")
def logs():
    try:
        return jsonify(get_recent_logs(100))
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ---------------------------------------------------------------------------
# API: Export CSV
# ---------------------------------------------------------------------------
def _rows_to_csv(rows: list, filename: str) -> Response:
    if not rows:
        return Response("No data", mimetype="text/plain")
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@app.route("/export/predictions")
def export_predictions():
    return _rows_to_csv(get_recent_predictions(500), "predictions.csv")

@app.route("/export/anomalies")
def export_anomalies():
    return _rows_to_csv(get_recent_anomalies(500), "anomalies.csv")


# ---------------------------------------------------------------------------
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False, use_reloader=False)
