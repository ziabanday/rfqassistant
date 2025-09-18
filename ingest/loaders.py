# ingest/loaders.py
from __future__ import annotations
import os
from pathlib import Path
import pdfplumber

def load_markdown(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")

def load_pdf(path: Path) -> str:
    text_parts = []
    with pdfplumber.open(str(path)) as pdf:
        for page in pdf.pages:
            text_parts.append(page.extract_text() or "")
    return "\n".join(text_parts)

def scan_seed_dir(seed_dir: str = "seed_kb"):
    root = Path(seed_dir)
    for p in sorted(root.glob("**/*")):
        if p.is_file() and p.suffix.lower() in {".md", ".pdf"}:
            yield p

def load_file(path: Path) -> str:
    if path.suffix.lower() == ".md":
        return load_markdown(path)
    if path.suffix.lower() == ".pdf":
        return load_pdf(path)
    raise ValueError(f"Unsupported file type: {path}")
