# agent/graph.py
from __future__ import annotations
import os, json, time, re, uuid
from pathlib import Path
from datetime import datetime, timedelta, date, timezone
from dotenv import load_dotenv
from openai import OpenAI

# ---- Budgets (v1 defaults) ----
CONF_MIN = float(os.getenv("CONF_MIN", "0.72"))
MAX_MS = int(os.getenv("MAX_MS", "8000"))              # per interaction
MAX_TOKENS_TOTAL = int(os.getenv("MAX_TOKENS", "6000"))
QA_MAX_TOKENS = int(os.getenv("QA_MAX_TOKENS", "350"))
RFQ_MAX_TOKENS = int(os.getenv("RFQ_MAX_TOKENS", "700"))

# Optional robust DB connector if you added config/db.py
try:
    from config.db import connect as _db_connect
except Exception:
    _db_connect = None

from agent.schemas import RFQJSON  # <-- new

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
EMBED_MODEL = os.getenv("EMBED_MODEL", "text-embedding-3-small")
CHAT_MODEL  = os.getenv("CHAT_MODEL",  "gpt-4o-mini")

def _conn():
    if _db_connect:
        return _db_connect()
    import psycopg2
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL not set")
    if "sslmode=" not in url:
        url = url + ("?sslmode=require" if "?" not in url else "&sslmode=require")
    return psycopg2.connect(url)

def embed(q: str):
    r = client.embeddings.create(model=EMBED_MODEL, input=[q])
    return r.data[0].embedding

def retrieve(query: str, k: int = 5):
    v = embed(query)
    try:
        with _conn() as con:
            with con.cursor() as cur:
                cur.execute("""
                    SELECT text, source, loc, 1 - (embedding <=> %s::vector) AS score
                    FROM chunks
                    ORDER BY embedding <=> %s::vector
                    LIMIT %s;
                """, (v, v, k))
                rows = cur.fetchall()
        return [{"text": r[0], "source": r[1], "loc": r[2], "score": float(r[3])} for r in rows]
    except Exception as e:
        raise RuntimeError(f"db_unreachable: {type(e).__name__}: {e}")

def classify(msg: str) -> str:
    m = msg.lower().strip()
    if re.search(r"\brfq\b", m) or "request for quotation" in m or "quotation for" in m \
       or "quote for" in m or m.startswith("draft"):
        return "draft_rfq"
    return "qna"

def answer_with_citations(question: str, contexts):
    ctx_txt = "\n\n---\n\n".join([c["text"] for c in contexts])
    sys_path = Path("agent/prompts/system.txt")
    sys_prompt = sys_path.read_text(encoding="utf-8") if sys_path.exists() else (
        "You are a grounded procurement assistant. Answer ONLY from the provided context. "
        "Return a concise, direct answer in plain text (2–4 sentences). No JSON, no lists unless asked."
    )
    user = (
        f"Question:\n{question}\n\n"
        f"Context snippets:\n{ctx_txt}\n\n"
        "Answer concisely in text only. Do not include JSON, headings, or citations in the text."
    )
    t0 = time.time()
    resp = client.chat.completions.create(
        model=CHAT_MODEL,
        messages=[{"role":"system","content":sys_prompt},
                  {"role":"user","content":user}],
        temperature=0.2, max_tokens=QA_MAX_TOKENS,
    )
    t_ms = int((time.time() - t0)*1000)
    raw = resp.choices[0].message.content
    # token usage (best-effort)
    usage = getattr(resp, "usage", None) or {}
    tokens_in = getattr(usage, "prompt_tokens", 0) or (usage.get("prompt_tokens") if isinstance(usage, dict) else 0) or 0
    tokens_out = getattr(usage, "completion_tokens", 0) or (usage.get("completion_tokens") if isinstance(usage, dict) else 0) or 0
    total_tokens = getattr(usage, "total_tokens", 0) or (usage.get("total_tokens") if isinstance(usage, dict) else 0) or (tokens_in + tokens_out)

    # Budget guard (soft): hand off only if BOTH time and tokens exceed caps
    if (t_ms > MAX_MS) and (total_tokens > MAX_TOKENS_TOTAL):
        return {
            "answer": "",
            "citations": [],
            "confidence": 0.0,
            "followups": ["Budget exceeded (time or tokens). Please retry with a shorter question or smaller top_k."],
            "limits": {"time_ms": t_ms, "tokens_in": tokens_in, "tokens_out": tokens_out},
            "intent": "qna",
            "handoff": "budget_exceeded"
        }
    try:
        obj = json.loads(raw)
    except Exception:
        obj = {
            "answer": raw,
            "citations": [],
            "confidence": 0.5,
            "followups": [],
            "limits": {"token_spent": 0, "time_ms": t_ms, "tokens_in": tokens_in, "tokens_out": tokens_out}
        }
    if not obj.get("citations"):
        obj["citations"] = [{"source": c["source"], "loc": c["loc"]} for c in contexts]
    obj.setdefault("limits", {})["time_ms"] = t_ms
    obj["limits"]["tokens_in"] = tokens_in
    obj["limits"]["tokens_out"] = tokens_out
    return obj

# ----------------- RFQ Drafting -----------------

def _default_due_date(delivery_deadline: date | None) -> str:
    if delivery_deadline:
        return (delivery_deadline - timedelta(days=3)).isoformat()
    return (date.today() + timedelta(days=10)).isoformat()

def draft_rfq(user_text: str) -> dict:
    """Minimal DraftRFQ path: JSON-first, schema-validated."""
    # Use KB optionally later; for v1 we draft directly from user_text
    rfq_prompt_path = Path("agent/prompts/rfq.txt")
    sys_prompt = rfq_prompt_path.read_text(encoding="utf-8") if rfq_prompt_path.exists() else \
        "Return strictly the RFQ_JSON described earlier, no prose."

    # Provide a tiny guidance object inferred from free text
    # (This is intentionally light; future versions will parse slots first.)
    now_iso = datetime.now(timezone.utc).isoformat()
    seed_meta = {
        "rfq_id": str(uuid.uuid4()),
        "metadata": {"buyer_org":"", "author":"agent", "created_at": now_iso}
    }

    user_msg = f"""
User request (free text):
{user_text}

If the message includes a delivery deadline, respect it per the rules.
If not, set due_date to { (date.today() + timedelta(days=10)).isoformat() }.
Return STRICT JSON ONLY. Here is a seed for ids and metadata; you must keep rfq_id and metadata.created_at:
{json.dumps(seed_meta)}
"""

    t0 = time.time()
    resp = client.chat.completions.create(
        model=CHAT_MODEL,
        messages=[{"role":"system","content":sys_prompt},
                  {"role":"user","content":user_msg}],
        temperature=0.2,
        response_format={"type": "json_object"},
        max_tokens=RFQ_MAX_TOKENS,
    )
    t_ms = int((time.time() - t0) * 1000)
    raw = resp.choices[0].message.content
    # usage accounting
    usage = getattr(resp, "usage", None) or {}
    tokens_in = getattr(usage, "prompt_tokens", 0) or (usage.get("prompt_tokens") if isinstance(usage, dict) else 0) or 0
    tokens_out = getattr(usage, "completion_tokens", 0) or (usage.get("completion_tokens") if isinstance(usage, dict) else 0) or 0
    total_tokens = getattr(usage, "total_tokens", 0) or (usage.get("total_tokens") if isinstance(usage, dict) else 0) or (tokens_in + tokens_out)

    # Budget guard (soft): hand off only if BOTH time and tokens exceed caps
    if (t_ms > MAX_MS) and (total_tokens > MAX_TOKENS_TOTAL):
        return {
            "handoff": "budget_exceeded",
            "error": "Budget exceeded (time or tokens).",
            "limits": {"time_ms": t_ms, "tokens_in": tokens_in, "tokens_out": tokens_out},
        }

    # Validate against schema
    try:
        obj = json.loads(raw)
        rfq = RFQJSON(**obj)  # raises if invalid
        # Ensure JSON-safe output (dates as strings, etc.)
        out = rfq.model_dump(mode="json")
        out["limits"] = {"time_ms": t_ms, "tokens_in": tokens_in, "tokens_out": tokens_out}
        out["confidence"] = 0.85
        return out
    except Exception as e:
        # Handoff when JSON invalid
        return {
            "handoff": "RFQ_JSON invalid or could not be parsed.",
            "error": str(e),
            "raw": raw[:1200],
            "limits": {"time_ms": t_ms, "tokens_in": tokens_in, "tokens_out": tokens_out},
        }

def route(user_text: str) -> dict:
    intent = classify(user_text)
    if intent == "draft_rfq":
        return draft_rfq(user_text)
    # Q&A path
    result = qa(user_text)
    result["intent"] = "qna"
    return result

def qa(question: str, top_k: int = 5):
    t0 = time.time()
    try:
        ctx = retrieve(question, k=top_k)
        ans = answer_with_citations(question, ctx)
        ans["intent"] = "qna"
        return ans
    except Exception as e:
        return {
            "answer": "",
            "citations": [],
            "confidence": 0.0,
            "followups": [
                "Database connection failed. Check internet/DNS and your DATABASE_URL.",
                "Re-run: python -m ingest.index --init --reindex --dir seed_kb"
            ],
            "error": str(e),
            "intent": "qna",
            "limits": {"token_spent": 0, "time_ms": int((time.time()-t0)*1000)}
        }
