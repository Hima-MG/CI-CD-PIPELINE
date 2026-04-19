import os
import json
import urllib.request
import urllib.error

# Key resolution: env var first, then the literal fallback value
GEMINI_API_KEY = os.environ.get(
    "GEMINI_API_KEY",
    "AIzaSyBcpQjLTBNcxvfHuxWgsdl254Nb5IMT9xo"   # dev-time default
)

GEMINI_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    "gemini-2.0-flash:generateContent?key={key}"
)


def _call_gemini(prompt: str) -> str:
    if not GEMINI_API_KEY:
        return "(Gemini API key not set — add GEMINI_API_KEY to environment)"

    url = GEMINI_URL.format(key=GEMINI_API_KEY)
    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"maxOutputTokens": 450, "temperature": 0.4}
    }).encode("utf-8")

    req = urllib.request.Request(
        url, data=payload,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            if "candidates" in result:
                return result["candidates"][0]["content"]["parts"][0]["text"]
            return "(AI response structure unexpected)"

    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")[:200]
        return f"(Gemini HTTP {e.code}: {body})"
    except urllib.error.URLError as e:
        return f"(Gemini unreachable: {e.reason})"
    except Exception as exc:
        return f"(Gemini error: {exc})"


def explain_build_failure(metrics: dict, prediction: str,
                          probability: float, risk_level: str) -> str:
    prompt = f"""You are a senior software quality engineer assisting a CI/CD pipeline.

Build analysis result:
- Outcome: {prediction}
- Defect Probability: {probability:.1%}
- Risk Level: {risk_level}

Key code metrics:
{json.dumps(metrics, indent=2)}

Provide:
1. Why this build is predicted to {prediction.lower()} (2-3 sentences)
2. The 2 most critical metrics driving this result and why
3. Concrete, actionable fixes a developer can implement today

Keep it concise and developer-friendly."""
    return _call_gemini(prompt)


def explain_anomaly(transaction_data: dict, score: float,
                    is_anomaly: bool, rollback: bool) -> str:
    status = "ANOMALY DETECTED" if is_anomaly else "Normal"
    prompt = f"""You are a financial security analyst monitoring a deployed payment system.

Transaction analysis result:
- Status: {status}
- Anomaly Score: {score:.4f}  (more negative = more anomalous; threshold ≈ 0)
- Auto Rollback: {"Yes" if rollback else "No"}
- Amount: ${transaction_data.get("Amount", "N/A")}
- Time: {transaction_data.get("Time", "N/A")} seconds

Explain:
1. What the anomaly score means in plain language
2. Why this transaction was {"flagged" if is_anomaly else "cleared"}
3. What the auto-rollback action means for system integrity
4. Recommended next steps for the operations team

Keep it short, clear, and actionable."""
    return _call_gemini(prompt)
