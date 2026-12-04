import json
from datetime import date
from uuid import UUID

from flask import Blueprint, abort, current_app, jsonify, request

from . import service
from .errors import ValidationError

bp = Blueprint("inspection", __name__, url_prefix="/api/v1/inspection")

# camelCase JSON key -> (snake_case field, kind, required)
REQUEST_SCHEMA = {
    "inspectionDate": ("inspection_date", "date", True),
    "category": ("category", "str", True),
    "department": ("department", "str", True),
    "subDepartment": ("sub_department", "str", False),
    "location": ("location", "str", False),
    "observation": ("observation", "str", False),
    "complianceStatus": ("compliance_status", "str", False),
    "targetDate": ("target_date", "date", False),
    "discussedWith": ("discussed_with", "str", False),
    "toBeIncludedInDispatcher": ("to_be_included_in_dispatcher", "str", True),
    "recommendations": ("recommendations", "str", False),
}


def _parse_date(value, name):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{name}: invalid date '{value}', expected yyyy-MM-dd")


def _observation_part():
    """The "observation" part is JSON. Browsers send it as a Blob (lands in
    request.files); curl -F 'observation=...' sends a plain form field."""
    if "observation" in request.files:
        raw = request.files["observation"].read().decode("utf-8")
    elif "observation" in request.form:
        raw = request.form["observation"]
    else:
        raise ValidationError("Required part 'observation' is not present")
    try:
        data = json.loads(raw)
    except ValueError:
        raise ValidationError("observation: malformed JSON")
    if not isinstance(data, dict):
        raise ValidationError("observation: expected a JSON object")

    req, errors = {}, []
    for key, (field, kind, required) in REQUEST_SCHEMA.items():
        value = data.get(key)
        if kind == "date":
            value = _parse_date(value, key) if value not in (None, "") else None
            if required and value is None:
                errors.append(f"{key}: must not be null")
        else:
            if value is not None and not isinstance(value, str):
                value = str(value)
            if required and (value is None or not value.strip()):
                errors.append(f"{key}: must not be blank")
        req[field] = value
    if errors:
        raise ValidationError("; ".join(errors))
    return req


def _photos(name):
    files = [f for f in request.files.getlist(name) if f and f.filename]
    limit = current_app.config["MAX_FILE_SIZE"]
    for f in files:
        f.stream.seek(0, 2)
        size = f.stream.tell()
        f.stream.seek(0)
        if size > limit:
            abort(413, f"File '{f.filename}' exceeds the maximum size of {limit // (1024 * 1024)} MB")
    return files


def _list_arg(name):
    # Accept both ?x=a&x=b and ?x=a,b, like Spring's List<String> binding
    values = []
    for v in request.args.getlist(name):
        values.extend(p.strip() for p in v.split(",") if p.strip())
    return values or None


def _date_arg(name):
    value = request.args.get(name)
    return _parse_date(value, name) if value else None


def _int_arg(name, default, minimum):
    value = request.args.get(name, "")
    if value == "":
        return default
    try:
        n = int(value)
    except ValueError:
        raise ValidationError(f"{name}: must be an integer")
    if n < minimum:
        raise ValidationError(f"{name}: must be at least {minimum}")
    return n


@bp.post("/", strict_slashes=False)
def create_inspection():
    response = service.create_observation(
        _observation_part(), _photos("inspection_photos"), _photos("complied_photos")
    )
    return jsonify(response), 201


@bp.put("/<uuid:observation_id>")
def update_inspection(observation_id: UUID):
    response = service.update_observation(
        observation_id, _observation_part(), _photos("inspection_photos"), _photos("complied_photos")
    )
    return jsonify(response), 201


@bp.get("/", strict_slashes=False)
def find_inspection_observation():
    result = service.find_observations(
        department=_list_arg("department"),
        category=_list_arg("category"),
        compliance_status=_list_arg("complianceStatus"),
        inspection_start_date=_date_arg("inspectionStartDate"),
        inspection_end_date=_date_arg("inspectionEndDate"),
        target_start_date=_date_arg("targetStartDate"),
        target_end_date=_date_arg("targetEndDate"),
        updated_on=_date_arg("updatedOn"),
        page=_int_arg("page", 0, 0),
        size=_int_arg("size", 25, 1),
    )
    return jsonify(result), 200
