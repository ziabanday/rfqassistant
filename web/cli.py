# web/cli.py
from __future__ import annotations
import sys, json, uuid
from agent.graph import classify, qa, draft_rfq
from tools.logger import append_run_log
from datetime import datetime, timezone

def main():
    q = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else input("Your message: ").strip()
    session_id = str(uuid.uuid4())
    label = classify(q)
    if label == "draft_rfq":
        result = draft_rfq(q)
    else:
        result = qa(q, top_k=3)
    print(json.dumps(result, indent=2, ensure_ascii=False))

    # ---- CSV Run Log (best-effort, no crash) ----
    try:
        limits = result.get("limits", {}) if isinstance(result, dict) else {}
        latency_ms = limits.get("time_ms", 0) or 0
        tokens_in = limits.get("tokens_in", 0) or 0
        tokens_out = limits.get("tokens_out", 0) or 0
        confidence = float(result.get("confidence", 0.0) or 0.0) if isinstance(result, dict) else 0.0
        # outcome
        if isinstance(result, dict) and "handoff" in result:
            outcome = "handoff"
        elif isinstance(result, dict) and "error" in result and result["error"]:
            outcome = "error"
        else:
            outcome = "answered"
        row = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "session_id": session_id,
            "intent": label,
            "latency_ms": latency_ms,
            "tokens_in": tokens_in,
            "tokens_out": tokens_out,
            "confidence": round(confidence, 3),
            "outcome": outcome,
        }
        append_run_log(row)
    except Exception:
        pass

if __name__ == "__main__":
    main()
