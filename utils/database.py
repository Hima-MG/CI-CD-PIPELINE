import sqlite3
import json
from datetime import datetime

DB_PATH = "pipeline.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH, timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row   # enables dict-style access
    return conn


def init_db():
    conn = get_connection()
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            inputs TEXT,
            prediction TEXT,
            defect_probability REAL,
            risk_level TEXT,
            gemini_explanation TEXT,
            timestamp TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS anomalies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            inputs TEXT,
            is_anomaly INTEGER,
            anomaly_score REAL,
            rollback_triggered INTEGER,
            gemini_explanation TEXT,
            timestamp TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_type TEXT,
            message TEXT,
            timestamp TEXT
        )
    """)

    conn.commit()
    conn.close()


def save_prediction(inputs, prediction, probability, risk_level, explanation=None):
    try:
        conn = get_connection()
        conn.execute("""
            INSERT INTO predictions
            (inputs, prediction, defect_probability, risk_level, gemini_explanation, timestamp)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (json.dumps(inputs), prediction, probability, risk_level,
              explanation, datetime.utcnow().isoformat()))
        conn.commit()
        conn.close()
    except Exception as e:
        print("DB Error (prediction):", e)


def save_anomaly(inputs, is_anomaly, score, rollback, explanation=None):
    try:
        conn = get_connection()
        conn.execute("""
            INSERT INTO anomalies
            (inputs, is_anomaly, anomaly_score, rollback_triggered, gemini_explanation, timestamp)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (json.dumps(inputs), int(is_anomaly), score, int(rollback),
              explanation, datetime.utcnow().isoformat()))
        conn.commit()
        conn.close()
    except Exception as e:
        print("DB Error (anomaly):", e)


def log_event(event_type, message):
    try:
        conn = get_connection()
        conn.execute(
            "INSERT INTO logs (event_type, message, timestamp) VALUES (?, ?, ?)",
            (event_type, message, datetime.utcnow().isoformat())
        )
        conn.commit()
        conn.close()
    except Exception as e:
        print("DB Error (log):", e)


def get_recent_predictions(limit=20):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM predictions ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    # row_factory=sqlite3.Row allows dict() conversion safely after close
    return [dict(r) for r in rows]


def get_recent_anomalies(limit=20):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM anomalies ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_recent_logs(limit=50):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM logs ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_stats():
    conn = get_connection()

    preds = conn.execute("SELECT prediction, defect_probability, risk_level, timestamp FROM predictions ORDER BY id DESC LIMIT 50").fetchall()
    anoms = conn.execute("SELECT is_anomaly, anomaly_score, timestamp FROM anomalies ORDER BY id DESC LIMIT 50").fetchall()

    conn.close()

    pred_list = [dict(r) for r in preds]
    anom_list = [dict(r) for r in anoms]

    total_p = len(pred_list)
    pass_c  = sum(1 for p in pred_list if p["prediction"] == "Pass")
    fail_c  = total_p - pass_c

    total_a = len(anom_list)
    flag_c  = sum(1 for a in anom_list if a["is_anomaly"])

    return {
        "predictions": {
            "total": total_p,
            "pass":  pass_c,
            "fail":  fail_c,
            "pass_rate": round(pass_c / total_p * 100, 1) if total_p else 0,
            "history": [
                {
                    "t":    p["timestamp"][:16].replace("T", " "),
                    "prob": round(p["defect_probability"] * 100, 1),
                    "risk": p["risk_level"],
                    "pred": p["prediction"],
                }
                for p in reversed(pred_list[:20])
            ]
        },
        "anomalies": {
            "total":   total_a,
            "flagged": flag_c,
            "normal":  total_a - flag_c,
            "flag_rate": round(flag_c / total_a * 100, 1) if total_a else 0,
            "history": [
                {
                    "t":       a["timestamp"][:16].replace("T", " "),
                    "score":   round(a["anomaly_score"], 5),
                    "anomaly": bool(a["is_anomaly"]),
                }
                for a in reversed(anom_list[:20])
            ]
        }
    }
