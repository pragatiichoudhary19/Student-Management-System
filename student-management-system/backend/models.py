"""Student validation rules and database queries.

The validation rules mirror frontend/js/validation.js. If you change one,
change the other. The backend is the authority.
"""
import re
import unicodedata

from database import get_connection

COURSES = ("B.Tech", "B.E.", "M.Tech", "BCA", "MCA", "B.Sc", "M.Sc", "BBA", "MBA", "B.Com")
GENDERS = ("Male", "Female", "Other", "Prefer not to say")
STATUSES = ("Active", "Inactive")

FIELDS = ("full_name", "roll_number", "email", "phone", "course", "branch",
          "year", "semester", "gender", "address", "status")

LABELS = {
    "full_name": "Full name", "roll_number": "Roll number", "email": "Email address",
    "phone": "Phone number", "course": "Course", "branch": "Branch", "year": "Year",
    "semester": "Semester", "gender": "Gender", "address": "Address", "status": "Status",
}

EMAIL_RE = re.compile(
    r"[A-Za-z0-9_%+-]+(\.[A-Za-z0-9_%+-]+)*@"
    r"([A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?\.)+[A-Za-z]{2,}"
)
PHONE_RE = re.compile(r"\+?[0-9]{10,15}")
ROLL_RE = re.compile(r"[A-Z0-9][A-Z0-9/-]{1,19}")

# Whitelist: user input never goes directly into ORDER BY.
SORT_OPTIONS = {
    "name_asc": "full_name COLLATE NOCASE ASC, id ASC",
    "name_desc": "full_name COLLATE NOCASE DESC, id DESC",
    "roll_asc": "roll_number COLLATE NOCASE ASC",
    "newest": "created_at DESC, id DESC",
}


class DuplicateError(Exception):
    """Raised when a unique field already belongs to another student."""

    def __init__(self, errors):
        super().__init__("Duplicate student record")
        self.errors = errors


# ---------------------------------------------------------------- validation

def _is_valid_name(value):
    """Letters in any language (including combining marks), spaces, . ' and -"""
    return value[0].isalpha() and all(
        ch.isalpha() or unicodedata.category(ch).startswith("M") or ch in " .'-"
        for ch in value
    )


def validate_student(payload):
    """Return (clean_data, errors). `errors` maps field name to a message."""
    data, errors = {}, {}

    for field in FIELDS:
        raw = payload.get(field)
        if field == "status" and raw is None:
            raw = "Active"
        # Only strings, plus integers for year and semester, are accepted.
        is_number = field in ("year", "semester") and type(raw) is int
        if raw is not None and not (isinstance(raw, str) or is_number):
            errors[field] = f"{LABELS[field]} has an invalid type."
            continue
        value = "" if raw is None else str(raw).strip()
        if not value:
            errors[field] = f"{LABELS[field]} is required."
            continue
        data[field] = value

    if "full_name" in data:
        name = " ".join(data["full_name"].split())
        if not 2 <= len(name) <= 100 or not _is_valid_name(name):
            errors["full_name"] = "Use 2-100 characters: letters, spaces, . ' or - only."
        data["full_name"] = name

    if "roll_number" in data:
        data["roll_number"] = data["roll_number"].upper()
        if not ROLL_RE.fullmatch(data["roll_number"]):
            errors["roll_number"] = "Use 2-20 letters or digits (- and / allowed after the first)."

    if "email" in data:
        data["email"] = data["email"].lower()
        if len(data["email"]) > 254 or not EMAIL_RE.fullmatch(data["email"]):
            errors["email"] = "Enter a valid email address, e.g. name@example.com."

    if "phone" in data:
        data["phone"] = re.sub(r"[ ()-]", "", data["phone"])
        if not PHONE_RE.fullmatch(data["phone"]):
            errors["phone"] = "Enter 10-15 digits, optionally starting with +."

    if "branch" in data and not 2 <= len(data["branch"]) <= 80:
        errors["branch"] = "Branch must be 2-80 characters."

    if "address" in data and not 5 <= len(data["address"]) <= 300:
        errors["address"] = "Address must be 5-300 characters."

    for field, allowed in (("course", COURSES), ("gender", GENDERS), ("status", STATUSES)):
        if field in data and data[field] not in allowed:
            errors[field] = f"Select a valid {LABELS[field].lower()}."

    for field, maximum in (("year", 5), ("semester", 10)):
        if field in data:
            allowed = [str(n) for n in range(1, maximum + 1)]
            if data[field] in allowed:
                data[field] = int(data[field])
            else:
                errors[field] = f"{LABELS[field]} must be between 1 and {maximum}."

    if "year" not in errors and "semester" not in errors:
        year, semester = data["year"], data["semester"]
        if semester not in (2 * year - 1, 2 * year):
            errors["semester"] = f"Year {year} has semesters {2 * year - 1} and {2 * year}."

    return data, errors


# ---------------------------------------------------------------- queries

def _escape_like(term):
    """Treat % and _ typed by the user as ordinary characters."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def list_students(db_path, search="", course="", year=None, status="", sort="name_asc"):
    clauses, params = [], []
    if search:
        pattern = f"%{_escape_like(search)}%"
        clauses.append("(full_name LIKE ? ESCAPE '\\' OR roll_number LIKE ? ESCAPE '\\')")
        params += [pattern, pattern]
    for column, value in (("course", course), ("year", year), ("status", status)):
        if value:
            clauses.append(f"{column} = ?")  # column names are fixed above
            params.append(value)

    sql = "SELECT * FROM students"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY " + SORT_OPTIONS[sort]

    with get_connection(db_path) as conn:
        return [dict(row) for row in conn.execute(sql, params)]


def get_student(db_path, student_id):
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
    return dict(row) if row else None


def _check_duplicates(conn, data, exclude_id=0):
    errors = {}
    for field in ("roll_number", "email"):
        found = conn.execute(
            f"SELECT 1 FROM students WHERE {field} = ? AND id != ?",
            (data[field], exclude_id),
        ).fetchone()
        if found:
            errors[field] = f"{LABELS[field]} '{data[field]}' is already registered."
    if errors:
        raise DuplicateError(errors)


def create_student(db_path, data):
    columns = ", ".join(FIELDS)
    marks = ", ".join("?" for _ in FIELDS)
    with get_connection(db_path) as conn:
        _check_duplicates(conn, data)
        cursor = conn.execute(
            f"INSERT INTO students ({columns}) VALUES ({marks})",
            [data[f] for f in FIELDS],
        )
        new_id = cursor.lastrowid
    return get_student(db_path, new_id)


def update_student(db_path, student_id, data):
    """Replace all editable fields. Returns None if the student does not exist."""
    assignments = ", ".join(f"{f} = ?" for f in FIELDS)
    with get_connection(db_path) as conn:
        if not conn.execute("SELECT 1 FROM students WHERE id = ?", (student_id,)).fetchone():
            return None
        _check_duplicates(conn, data, exclude_id=student_id)
        conn.execute(
            f"UPDATE students SET {assignments}, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            [data[f] for f in FIELDS] + [student_id],
        )
    return get_student(db_path, student_id)


def delete_student(db_path, student_id):
    with get_connection(db_path) as conn:
        return conn.execute("DELETE FROM students WHERE id = ?", (student_id,)).rowcount > 0


def get_stats(db_path, recent_limit=5):
    with get_connection(db_path) as conn:
        totals = conn.execute(
            """SELECT COUNT(*) AS total,
                      COALESCE(SUM(status = 'Active'), 0) AS active,
                      COALESCE(SUM(status = 'Inactive'), 0) AS inactive,
                      COALESCE(SUM(created_at >= datetime('now', '-30 days')), 0) AS new_last_30_days
               FROM students"""
        ).fetchone()
        recent = conn.execute(
            "SELECT * FROM students ORDER BY created_at DESC, id DESC LIMIT ?", (recent_limit,)
        ).fetchall()
        by_course = conn.execute(
            "SELECT course, COUNT(*) AS count FROM students GROUP BY course ORDER BY count DESC, course"
        ).fetchall()
    return {
        **dict(totals),
        "recent_students": [dict(r) for r in recent],
        "by_course": [dict(r) for r in by_course],
    }
