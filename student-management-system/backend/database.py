"""SQLite connection handling, schema creation and sample data."""
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "database" / "students.db"

# NOCASE makes uniqueness case-insensitive: "cs101" and "CS101" are the same roll number.
SCHEMA = """
CREATE TABLE IF NOT EXISTS students (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name   TEXT    NOT NULL,
    roll_number TEXT    NOT NULL COLLATE NOCASE UNIQUE,
    email       TEXT    NOT NULL COLLATE NOCASE UNIQUE,
    phone       TEXT    NOT NULL,
    course      TEXT    NOT NULL,
    branch      TEXT    NOT NULL,
    year        INTEGER NOT NULL CHECK (year BETWEEN 1 AND 5),
    semester    INTEGER NOT NULL CHECK (semester BETWEEN 1 AND 10),
    gender      TEXT    NOT NULL CHECK (gender IN ('Male', 'Female', 'Other', 'Prefer not to say')),
    address     TEXT    NOT NULL,
    status      TEXT    NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'Inactive')),
    created_at  TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

# Fictional demonstration records.
# (name, roll, email, phone, course, branch, year, semester, gender, address, status)
SAMPLE_STUDENTS = [
    ("Aarav Sharma", "CS2023001", "aarav.sharma@example.com", "9000000001", "B.Tech", "Computer Science", 3, 5, "Male", "12 Sample Street, Indore", "Active"),
    ("Diya Patel", "CS2023002", "diya.patel@example.com", "9000000002", "B.Tech", "Computer Science", 3, 5, "Female", "45 Demo Colony, Bhopal", "Active"),
    ("Rohan Verma", "IT2024011", "rohan.verma@example.com", "9000000003", "B.Tech", "Information Technology", 2, 3, "Male", "8 Example Nagar, Ujjain", "Active"),
    ("Ananya Iyer", "MCA2025004", "ananya.iyer@example.com", "9000000004", "MCA", "Computer Applications", 2, 3, "Female", "23 Test Road, Pune", "Active"),
    ("Kabir Khan", "ME2022017", "kabir.khan@example.com", "9000000005", "B.Tech", "Mechanical Engineering", 4, 7, "Male", "5 Placeholder Lane, Jaipur", "Inactive"),
    ("Meera Nair", "BCA2025021", "meera.nair@example.com", "9000000006", "BCA", "Computer Applications", 2, 3, "Female", "77 Sample Avenue, Kochi", "Active"),
    ("Vivaan Gupta", "MBA2026002", "vivaan.gupta@example.com", "9000000007", "MBA", "Finance", 1, 1, "Male", "19 Demo Park, Delhi", "Active"),
    ("Sara Thomas", "SC2026009", "sara.thomas@example.com", "9000000008", "B.Sc", "Data Science", 1, 1, "Female", "31 Example Street, Mumbai", "Active"),
]


def resolve_db_path(path=None):
    """Explicit argument wins, then the STUDENT_DB_PATH variable, then the default."""
    return Path(path or os.environ.get("STUDENT_DB_PATH") or DEFAULT_DB_PATH)


@contextmanager
def get_connection(db_path):
    """Yield a connection; commit on success, roll back on error, always close."""
    conn = sqlite3.connect(db_path, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_db(db_path, seed=True):
    """Create the table if needed.

    Sample data is inserted only when the table is first created, so records you
    delete stay deleted after a restart.
    """
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    with get_connection(db_path) as conn:
        existed = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'students'"
        ).fetchone()
        conn.execute(SCHEMA)
        if seed and not existed:
            _seed(conn)


def _seed(conn):
    now = datetime.now(timezone.utc)
    total = len(SAMPLE_STUDENTS)
    for index, student in enumerate(SAMPLE_STUDENTS):
        # Stagger timestamps so "Recently added" has a meaningful order.
        stamp = (now - timedelta(days=(total - index) * 3)).strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            """INSERT INTO students (full_name, roll_number, email, phone, course, branch,
                   year, semester, gender, address, status, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (*student, stamp, stamp),
        )
