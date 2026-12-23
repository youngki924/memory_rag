import os

from dotenv import load_dotenv
from psycopg.conninfo import make_conninfo

load_dotenv()


def database_uri() -> str:
    """Return DATABASE_URL or compose a connection string from POSTGRES_* settings."""
    if database_url := os.getenv("DATABASE_URL"):
        return database_url

    return make_conninfo(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB", "memory_rag"),
        user=os.getenv("POSTGRES_USER", "memory_rag"),
        password=os.getenv("POSTGRES_PASSWORD", "memory_rag_dev"),
    )
