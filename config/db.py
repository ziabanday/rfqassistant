# config/db.py
from __future__ import annotations
import os
from urllib.parse import urlparse, unquote
import psycopg2
from dotenv import load_dotenv

load_dotenv()

def connect():
    """
    Robust connector for Supabase Postgres.
    Accepts DATABASE_URL (possibly with URL-encoded password) and forces sslmode=require.
    Falls back to discrete PG* env vars if needed.
    """
    url = os.getenv("DATABASE_URL")
    if not url:
        # fallback to discrete env vars if user prefers
        host = os.getenv("PGHOST")
        user = os.getenv("PGUSER", "postgres")
        pwd  = os.getenv("PGPASSWORD")
        db   = os.getenv("PGDATABASE", "postgres")
        port = int(os.getenv("PGPORT", "5432"))
        if not (host and pwd):
            raise RuntimeError("DATABASE_URL or PGHOST/PGPASSWORD must be set")
        return psycopg2.connect(host=host, user=user, password=pwd, dbname=db, port=port, sslmode="require")

    p = urlparse(url)
    # p.username might be None if malformed; default to 'postgres'
    user = p.username or "postgres"
    pwd  = unquote(p.password or "")
    host = p.hostname
    port = p.port or 5432
    db   = p.path.lstrip("/") or "postgres"

    if not (host and pwd):
        raise RuntimeError("Malformed DATABASE_URL. Ensure password is URL-encoded if it contains special characters.")

    return psycopg2.connect(host=host, user=user, password=pwd, dbname=db, port=port, sslmode="require")
