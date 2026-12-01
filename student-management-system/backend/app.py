"""Application entry point: serves the REST API and the static frontend."""
import os
import sqlite3
from pathlib import Path

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from database import init_db, resolve_db_path
from routes import api

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


def create_app(db_path=None, seed=True):
    app = Flask(__name__, static_folder=str(FRONTEND_DIR), static_url_path="")
    app.config["DB_PATH"] = resolve_db_path(db_path)
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024  # reject oversized requests

    init_db(app.config["DB_PATH"], seed=seed)
    app.register_blueprint(api)

    @app.get("/")
    def index():
        return app.send_static_file("index.html")

    @app.errorhandler(HTTPException)
    def handle_http_error(exc):
        if request.path.startswith("/api"):
            return jsonify(success=False, message=exc.description), exc.code
        return exc

    @app.errorhandler(sqlite3.Error)
    def handle_database_error(exc):
        app.logger.exception("Database error")
        return jsonify(success=False, message="A database error occurred. Please try again."), 500

    @app.errorhandler(Exception)
    def handle_unexpected_error(exc):
        app.logger.exception("Unhandled error")
        return jsonify(success=False, message="An unexpected server error occurred."), 500

    return app


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    # Local use only: bound to 127.0.0.1 with the debugger off.
    create_app().run(host="127.0.0.1", port=port, debug=False)
