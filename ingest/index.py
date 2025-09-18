# ingest/index.py
from __future__ import annotations
import os, sys, argparse, uuid
from pathlib import Path
from dotenv import load_dotenv
import psycopg2
import psycopg2.extras as extras

from ingest.loaders import scan_seed_dir, load_file
from ingest.chunk import chunk_text
from ingest.embed import embed_texts, embedding_dim

load_dotenv()

DDL = f"""
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS docs(
  id SERIAL PRIMARY KEY,
  path TEXT UNIQUE NOT NULL,
  title TEXT,
  created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS chunks(
  id BIGSERIAL PRIMARY KEY,
  doc_id INTEGER REFERENCES docs(id) ON DELETE CASCADE,
  chunk_uid TEXT NOT NULL,
  text TEXT NOT NULL,
  source TEXT NOT NULL,
  loc TEXT,
  embedding vector({embedding_dim()})
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_chunks_doc ON chunks(doc_id);
CREATE INDEX IF NOT EXISTS idx_chunks_embedding ON chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
"""

def connect():
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set in .env")
    return psycopg2.connect(url)

def init_db():
    with connect() as con:
        with con.cursor() as cur:
            cur.execute(DDL)
    print("✅ Schema ensured (docs, chunks, pgvector).")

def upsert_doc(cur, path: str, title: str | None):
    cur.execute("INSERT INTO docs(path, title) VALUES (%s, %s) ON CONFLICT (path) DO UPDATE SET title = EXCLUDED.title RETURNING id;", (path, title))
    return cur.fetchone()[0]

def clear_doc_chunks(cur, doc_id: int):
    cur.execute("DELETE FROM chunks WHERE doc_id = %s;", (doc_id,))

def add_chunks(cur, doc_id: int, rows):
    # rows: list of (chunk_uid, text, source, loc, embedding)
    extras.execute_values(
        cur,
        "INSERT INTO chunks(doc_id, chunk_uid, text, source, loc, embedding) VALUES %s",
        [(doc_id, *r) for r in rows],
        page_size=200
    )

def index_seed(seed_dir: str = "seed_kb", reindex: bool = False):
    paths = list(scan_seed_dir(seed_dir))
    if not paths:
        print("No files found in seed_kb/")
        return
    with connect() as con:
        with con.cursor() as cur:
            for p in paths:
                text = load_file(p)
                if not text.strip():
                    print(f"⚠️ Skipping empty file: {p}")
                    continue
                doc_id = upsert_doc(cur, str(p), p.stem)
                if reindex:
                    clear_doc_chunks(cur, doc_id)
                chunks = chunk_text(text)
                embs = embed_texts(chunks)
                rows = []
                for i, (ch, emb) in enumerate(zip(chunks, embs), start=1):
                    chunk_uid = f"{p.name}::c{i}"
                    # loc keeps a stable human-readable anchor
                    loc = f"{p.name} §{i}"
                    rows.append((chunk_uid, ch, str(p), loc, emb))
                add_chunks(cur, doc_id, rows)
        con.commit()
    print(f"✅ Indexed {len(paths)} files from {seed_dir}")

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--init", action="store_true", help="create schema if needed")
    ap.add_argument("--reindex", action="store_true", help="clear existing chunks per doc and reinsert")
    ap.add_argument("--dir", default="seed_kb", help="folder to index")
    args = ap.parse_args(argv)

    if args.init:
        init_db()
    index_seed(args.dir, reindex=args.reindex)

if __name__ == "__main__":
    main()
