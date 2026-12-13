import os
from pathlib import Path
import psycopg
from psycopg.rows import dict_row
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

def connect():
    """One connection = one transaction: commits on success, rolls back on error."""
    schema = os.getenv("DB_SCHEMA", "public")
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row,
                           options=f"-c search_path={schema}")
