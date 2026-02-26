import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'timetracker.db')


def get_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_connection()
    with conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS projects (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                name       TEXT NOT NULL UNIQUE CHECK(LENGTH(name) <= 50),
                created_at DATETIME DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS tasks (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                name       TEXT NOT NULL CHECK(LENGTH(name) <= 50),
                created_at DATETIME DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS time_entries (
                id                      INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id                 INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
                project_id              INTEGER REFERENCES projects(id) ON DELETE SET NULL,
                started_at              DATETIME NOT NULL,
                stopped_at              DATETIME,
                paused_duration_seconds INTEGER NOT NULL DEFAULT 0,
                created_at              DATETIME DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS app_state (
                id              INTEGER PRIMARY KEY CHECK(id = 1),
                active_entry_id INTEGER REFERENCES time_entries(id) ON DELETE SET NULL,
                paused_at       DATETIME
            );

            INSERT OR IGNORE INTO app_state (id, active_entry_id, paused_at)
            VALUES (1, NULL, NULL);
        """)

        # Migrations for existing databases
        # Add project_id to time_entries if upgrading from old schema
        try:
            conn.execute("""
                ALTER TABLE time_entries
                ADD COLUMN project_id INTEGER REFERENCES projects(id) ON DELETE SET NULL
            """)
        except Exception:
            pass  # column already exists

        # Remove project_id from tasks if upgrading from old schema
        try:
            conn.execute("ALTER TABLE tasks DROP COLUMN project_id")
        except Exception:
            pass  # column doesn't exist or already removed

    conn.close()
