# config/settings.py
from __future__ import annotations
import os
from dataclasses import dataclass
from dotenv import load_dotenv

# Load .env from project root
load_dotenv()

def _req(name: str) -> str:
    v = os.getenv(name)
    if not v:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return v

@dataclass(frozen=True)
class Settings:
    openai_api_key: str = _req("OPENAI_API_KEY")
    supabase_url: str = _req("SUPABASE_URL")
    supabase_anon_key: str = _req("SUPABASE_ANON_KEY")
    # Optional if you’ll connect directly to Postgres/pgvector
    database_url: str | None = os.getenv("DATABASE_URL")

settings = Settings()

if __name__ == "__main__":
    # Minimal sanity check without printing secrets
    print("OpenAI key starts with:", settings.openai_api_key[:7])
    print("Supabase URL:", settings.supabase_url)
    print("Database URL set?:", bool(settings.database_url))
