# AI-Enhanced CI/CD Pipeline for Finance Software

An end-to-end AI-powered CI/CD system combining XGBoost build failure prediction,
Isolation Forest anomaly detection, Gemini AI explanations, and Jenkins pipeline integration.

---

## Project Structure

```
project/
├── app.py                  # Flask application (all routes)
├── train_anomaly.py        # Isolation Forest training script
├── trainmodel.py           # XGBoost training script
├── Jenkinsfile             # Jenkins pipeline definition
├── requirements.txt
├── pipeline.db             # SQLite database (auto-created)
├── models/
│   ├── model.pkl           # Trained XGBoost model
│   └── anomaly_model.pkl   # Trained Isolation Forest + scaler
├── templates/
│   ├── index.html          # Build Failure Prediction UI
│   └── anomaly.html        # Anomaly Detection UI
├── static/
│   └── css/style.css       # Shared dark-theme stylesheet
├── utils/
│   ├── database.py         # SQLite helpers
│   └── gemini.py           # Gemini API integration
└── data/
    ├── Train_data.csv
    └── Test_data.csv
```

---

## Quick Start

### 1. Install dependencies

```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

pip install -r requirements.txt
```

### 2. Train models (XGBoost already trained — only anomaly needed)

```bash
python train_anomaly.py
```

### 3. Set Gemini API key

```bash
# Windows PowerShell
$env:GEMINI_API_KEY = "your-key-here"

# Linux/macOS
export GEMINI_API_KEY="your-key-here"
```

Get a free key at: https://aistudio.google.com/

### 4. Run the Flask app

```bash
python app.py
```

Open http://localhost:5000 in your browser.

---

## API Reference

### `POST /predict`
Predict build failure using XGBoost.

**Request body** (all fields default to 0 if omitted):
```json
{
  "LOC_TOTAL": 320,
  "CYCLOMATIC_COMPLEXITY": 15,
  "BRANCH_COUNT": 12,
  "HALSTEAD_EFFORT": 8500,
  "LOC_EXECUTABLE": 200,
  "NUM_OPERATORS": 170,
  "NUM_OPERANDS": 180
}
```

**Response:**
```json
{
  "prediction": "Pass",
  "defect_probability": 0.3529,
  "risk_level": "Medium"
}
```

Risk levels: `Low` (<30%), `Medium` (30–70%), `High` (>70%)

---

### `POST /anomaly`
Detect anomalous transactions using Isolation Forest.

**Request body:**
```json
{
  "Amount": 149.62,
  "Time": 0,
  "V1": -1.36,
  "V2": -0.07,
  ...
  "V28": -0.02
}
```

**Response:**
```json
{
  "anomaly": true,
  "anomaly_score": -0.0806,
  "rollback": true,
  "alert": "ALERT: Anomalous transaction detected. Auto-rollback triggered."
}
```

---

### `POST /gemini-explain`
Get an AI explanation from Gemini 2.0 Flash.

**Request body (predict mode):**
```json
{
  "mode": "predict",
  "metrics": { ... },
  "prediction": "Fail",
  "defect_probability": 0.82,
  "risk_level": "High"
}
```

**Request body (anomaly mode):**
```json
{
  "mode": "anomaly",
  "metrics": { "Amount": 8500, "Time": 406 },
  "anomaly_score": -0.08,
  "anomaly": true,
  "rollback": true
}
```

**Response:**
```json
{
  "explanation": "This build shows elevated defect risk due to..."
}
```

---

### `GET /history/predictions`
Returns last 20 build predictions from SQLite.

### `GET /history/anomalies`
Returns last 20 anomaly scans from SQLite.

---

## Jenkins Pipeline

### Prerequisites
- Jenkins with Pipeline plugin installed
- `curl` available on the Jenkins agent
- Flask app running and reachable from Jenkins agent
- Gemini API key stored as a Jenkins credential with ID `GEMINI_API_KEY`

### Pipeline Stages

| Stage | Description |
|-------|-------------|
| Code Commit | Logs commit metadata |
| Extract Code Metrics | Simulates static analysis (mock data) |
| ML Build Failure Prediction | Calls `/predict` API |
| Quality Gate | Halts pipeline + fetches Gemini explanation if `Fail` |
| Deploy | Simulates deployment to staging |
| Post-Deployment Anomaly Check | Calls `/anomaly` API with sample transaction |
| Rollback Check | Executes rollback + Gemini alert if anomaly detected |

### Running Jenkins

```bash
java -jar jenkins.war --httpPort=8080
```

Open http://localhost:8080, create a Pipeline job, point it to this repo's Jenkinsfile.

---

## Database Schema

**predictions**
| Column | Type |
|--------|------|
| id | INTEGER PK |
| inputs | TEXT (JSON) |
| prediction | TEXT |
| defect_probability | REAL |
| risk_level | TEXT |
| gemini_explanation | TEXT |
| timestamp | TEXT |

**anomalies**
| Column | Type |
|--------|------|
| id | INTEGER PK |
| inputs | TEXT (JSON) |
| is_anomaly | INTEGER |
| anomaly_score | REAL |
| rollback_triggered | INTEGER |
| gemini_explanation | TEXT |
| timestamp | TEXT |

**logs** — event_type, message, timestamp for all API calls and errors.

---

## Technology Stack

| Component | Technology |
|-----------|-----------|
| Frontend | HTML5, CSS3, Vanilla JS (fetch API) |
| Backend | Python Flask 3.x |
| ML — Build | XGBoost Classifier |
| ML — Anomaly | Isolation Forest (scikit-learn) |
| AI Explanations | Gemini 2.0 Flash (Google) |
| Database | SQLite via Python stdlib |
| CI/CD | Jenkins Declarative Pipeline |
