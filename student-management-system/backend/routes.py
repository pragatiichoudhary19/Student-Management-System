"""REST API endpoints.

Success: {"success": true, "data": ..., "message": "..."}
Failure: {"success": false, "message": "...", "errors": {field: message}}
"""
from flask import Blueprint, current_app, jsonify, request

import models

api = Blueprint("api", __name__, url_prefix="/api")

SQLITE_MAX_INT = 2**63 - 1


def success(data=None, message=None, status=200):
    body = {"success": True, "data": data}
    if message:
        body["message"] = message
    return jsonify(body), status


def failure(message, status, errors=None):
    body = {"success": False, "message": message}
    if errors:
        body["errors"] = errors
    return jsonify(body), status


def not_found():
    return failure("Student not found.", 404)


def db_path():
    return current_app.config["DB_PATH"]


def read_student_payload():
    """Return (data, None) when valid, otherwise (None, error_response)."""
    # Requiring JSON also stops other websites from posting plain HTML forms here.
    if not request.is_json:
        return None, failure("Content-Type must be application/json.", 415)
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return None, failure("Request body must be a valid JSON object.", 400)
    data, errors = models.validate_student(payload)
    if errors:
        return None, failure("Please correct the highlighted fields.", 400, errors)
    return data, None


@api.get("/students")
def list_students():
    args = request.args
    sort = args.get("sort", "name_asc")
    year = args.get("year", "").strip()
    if sort not in models.SORT_OPTIONS:
        return failure("Invalid sort option.", 400)
    if year and year not in ("1", "2", "3", "4", "5"):
        return failure("Year filter must be between 1 and 5.", 400)
    students = models.list_students(
        db_path(),
        search=args.get("search", "").strip()[:100],
        course=args.get("course", "").strip(),
        year=int(year) if year else None,
        status=args.get("status", "").strip(),
        sort=sort,
    )
    return success(students)


@api.get("/students/<int:student_id>")
def get_student(student_id):
    student = models.get_student(db_path(), student_id) if student_id <= SQLITE_MAX_INT else None
    return success(student) if student else not_found()


@api.post("/students")
def create_student():
    data, error = read_student_payload()
    if error:
        return error
    try:
        student = models.create_student(db_path(), data)
    except models.DuplicateError as exc:
        return failure("A student with these details already exists.", 409, exc.errors)
    response, status = success(student, f"{student['full_name']} was registered.", 201)
    response.headers["Location"] = f"/api/students/{student['id']}"
    return response, status


@api.put("/students/<int:student_id>")
def update_student(student_id):
    if student_id > SQLITE_MAX_INT:
        return not_found()
    data, error = read_student_payload()
    if error:
        return error
    try:
        student = models.update_student(db_path(), student_id, data)
    except models.DuplicateError as exc:
        return failure("A student with these details already exists.", 409, exc.errors)
    if not student:
        return not_found()
    return success(student, f"{student['full_name']} was updated.")


@api.delete("/students/<int:student_id>")
def delete_student(student_id):
    if student_id > SQLITE_MAX_INT or not models.delete_student(db_path(), student_id):
        return not_found()
    return success(message="Student record deleted.")


@api.get("/stats")
def stats():
    return success(models.get_stats(db_path()))
