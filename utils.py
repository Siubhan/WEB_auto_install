import os
import sqlite3


def get_db_connection():
    return sqlite3.connect(os.environ.get("DATABASE_PATH", "supplies.db"), check_same_thread=False)
