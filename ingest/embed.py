# ingest/embed.py
from __future__ import annotations
import os
from typing import List
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

_EMBED_MODEL = os.getenv("EMBED_MODEL", "text-embedding-3-small")  # 1536 dims

_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def embed_texts(texts: List[str]) -> List[List[float]]:
    # Batches automatically via OpenAI client; keep tiny batches (<=64) to be safe
    resp = _client.embeddings.create(model=_EMBED_MODEL, input=texts)
    return [d.embedding for d in resp.data]

def embedding_dim() -> int:
    return 1536  # for text-embedding-3-small
