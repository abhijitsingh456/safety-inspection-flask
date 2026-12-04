import logging
from datetime import datetime, timezone

from flask import jsonify, request
from werkzeug.exceptions import HTTPException, NotFound

from .extensions import db

log = logging.getLogger(__name__)


class DataIntegrityError(Exception):
    pass


class ResourceNotFoundError(Exception):
    pass


class ValidationError(Exception):
    pass


def error_response(status, error, message):
    body = {
        "time": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "status": status,
        "error": error,
        "message": message,
        "path": request.path,
    }
    return jsonify(body), status


def register_error_handlers(app):
    @app.errorhandler(DataIntegrityError)
    def handle_data_integrity(ex):
        log.warning("A conflict occurred: path=%s, message=%s", request.path, ex)
        return error_response(409, "Conflict", str(ex))

    @app.errorhandler(ResourceNotFoundError)
    def handle_resource_not_found(ex):
        log.warning("Resource not found: path=%s, message=%s", request.path, ex)
        return error_response(404, "Not Found", str(ex))

    @app.errorhandler(ValidationError)
    def handle_validation(ex):
        return error_response(400, "Bad Request", str(ex))

    @app.errorhandler(NotFound)
    def handle_no_route(ex):
        # no logging — to avoid clogging logs from routine scanner/bot noise
        return error_response(404, "Not Found", "Resource not found")

    @app.errorhandler(HTTPException)
    def handle_http(ex):
        return error_response(ex.code, ex.name, ex.description)

    @app.errorhandler(Exception)
    def handle_generic(ex):
        db.session.rollback()
        log.exception("Unhandled exception at path=%s %s", request.path, ex)
        return error_response(500, "Internal Server Error", "Unexpected Error")
