import os
import sqlite3
from pathlib import Path
from db_inits.migrate import migrate


def get_db_connection():
    path = Path(os.environ.get("DATABASE_PATH", "supplies.db"))
    if not path.is_file():
        raise RuntimeError("SQLite database not found. Set DATABASE_PATH to a working copy.")
    conn = sqlite3.connect(path, timeout=5)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        migrate(conn)
        return conn
    except Exception:
        conn.close()
        raise
