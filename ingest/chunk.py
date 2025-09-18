# ingest/chunk.py
from __future__ import annotations
import re
from typing import List

def chunk_text(text: str, max_tokens: int = 900, overlap: int = 100) -> List[str]:
    """
    Very simple heuristic chunker: split on double newlines, then merge until ~max_tokens (~chars proxy).
    We treat 1 token ~ 4 chars for a conservative proxy.
    """
    target_len = max_tokens * 4
    segments = [s.strip() for s in re.split(r"\n{2,}", text) if s.strip()]
    chunks, buf = [], []
    total = 0
    for seg in segments:
        if total + len(seg) + 2 > target_len and buf:
            chunks.append("\n\n".join(buf))
            buf, total = [], 0
        buf.append(seg)
        total += len(seg) + 2
    if buf:
        chunks.append("\n\n".join(buf))
    # add small overlaps (prefix of previous)
    if overlap > 0 and len(chunks) > 1:
        over_chars = overlap * 4
        with_overlap = []
        prev_tail = ""
        for ch in chunks:
            with_overlap.append((prev_tail + ch).strip())
            prev_tail = ch[:over_chars]
        chunks = with_overlap
    return chunks
