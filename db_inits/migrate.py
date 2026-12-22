"""Non-destructive, transactional schema upgrade for the existing course DB."""
import os
import sqlite3
from pathlib import Path

SCHEMA_VERSION = 1

INDEXES = (
    "CREATE UNIQUE INDEX IF NOT EXISTS ux_schedule_slot ON work_schedule(box_id,schedule_date,work_hour)",
    "CREATE INDEX IF NOT EXISTS idx_schedule_date ON work_schedule(schedule_date)",
    "CREATE INDEX IF NOT EXISTS idx_client_cars_client ON client_cars(client_id)",
    "CREATE INDEX IF NOT EXISTS idx_equipment_mount ON equipment(mount_id,is_to_mount)",
    "CREATE INDEX IF NOT EXISTS idx_mount_car ON mount(client_car_id)",
    "CREATE INDEX IF NOT EXISTS idx_mount_status ON mount(status_id)",
    "CREATE INDEX IF NOT EXISTS idx_mount_schedule ON mount(schedule_id)",
    "CREATE UNIQUE INDEX IF NOT EXISTS ux_active_slot ON mount_slots(schedule_id) WHERE active=1",
)


def migrate(conn):
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if version == SCHEMA_VERSION:
        return
    if version != 0:
        raise RuntimeError(f"Unsupported database version: {version}")
    conn.execute("BEGIN IMMEDIATE")
    try:
        # Recheck inside the write lock so simultaneous starts are safe.
        if conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION:
            conn.commit()
            return
        expected = {
            "work_schedule": {"schedule_id", "box_id", "schedule_date", "work_hour", "is_free"},
            "equipment": {"mount_id", "device_id", "quantity", "is_to_mount"},
            "mount": {"mount_id", "client_car_id", "schedule_id", "status_id"},
            "type_device": {"type_id", "price_mount"},
        }
        for table, columns in expected.items():
            current = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
            if not columns <= current:
                raise RuntimeError(f"Legacy schema mismatch in {table}; restore a compatible database copy")
        conn.execute("ALTER TABLE type_device ADD COLUMN duration_minutes INTEGER NOT NULL DEFAULT 60 CHECK(duration_minutes > 0)")
        conn.execute("ALTER TABLE mount ADD COLUMN duration_minutes INTEGER")
        conn.execute("ALTER TABLE mount ADD COLUMN stock_reserved INTEGER NOT NULL DEFAULT 0 CHECK(stock_reserved IN (0,1))")
        conn.execute("ALTER TABLE equipment ADD COLUMN unit_price NUMERIC")
        conn.execute("ALTER TABLE equipment ADD COLUMN installation_price NUMERIC")
        conn.execute("""CREATE TABLE mount_slots (
            mount_id INTEGER NOT NULL REFERENCES mount(mount_id) ON DELETE CASCADE,
            schedule_id INTEGER NOT NULL REFERENCES work_schedule(schedule_id) ON DELETE CASCADE,
            active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
            PRIMARY KEY (mount_id,schedule_id)
        )""")
        conn.execute("INSERT INTO mount_slots(mount_id,schedule_id) SELECT mount_id,schedule_id FROM mount WHERE schedule_id IS NOT NULL")
        for statement in INDEXES:
            conn.execute(statement)
        conn.execute("INSERT INTO status(status_id,name) VALUES (8,'Отменён') ON CONFLICT(status_id) DO NOTHING")
        if conn.execute("SELECT name FROM status WHERE status_id=8").fetchone()[0] != "Отменён":
            raise RuntimeError("Status 8 already has a different meaning")
        conn.execute("PRAGMA user_version = 1")
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def main():
    path = Path(os.environ.get("DATABASE_PATH", "working.db"))
    if not path.is_file():
        raise SystemExit("Set DATABASE_PATH to an existing working copy, not an empty database.")
    with sqlite3.connect(path) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        migrate(conn)
    print("Schema version 1 ready.")


if __name__ == "__main__":
    main()
