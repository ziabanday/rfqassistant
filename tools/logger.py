# tools/logger.py
from __future__ import annotations
import os, csv
from datetime import datetime, timezone

FIELDS = [
    "ts", "session_id", "intent", "latency_ms", "tokens_in", "tokens_out", "confidence", "outcome"
]

def append_run_log(row: dict, path: str = "logs/run_log.csv") -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    new_file = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            w.writeheader()
        # Only keep known fields to avoid KeyError
        clean = {k: row.get(k, "") for k in FIELDS}
        if not clean.get("ts"):
            clean["ts"] = datetime.now(timezone.utc).isoformat()
        w.writerow(clean)
