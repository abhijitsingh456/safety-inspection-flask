import hashlib
import io
import uuid
from datetime import date

import pytest
from werkzeug.datastructures import FileStorage

from app import service
from app.errors import DataIntegrityError, ResourceNotFoundError
from app.extensions import db
from app.models import InspectionObservation


def make_request(**overrides):
    req = {
        "inspection_date": date(2025, 5, 1),
        "category": "GENERAL INSPECTION",
        "department": "BF",
        "sub_department": "BF-3",
        "location": "CH-4",
        "observation": "Dust accumulation",
        "compliance_status": "NOT COMPLIED",
        "target_date": date(2025, 5, 10),
        "discussed_with": None,
        "to_be_included_in_dispatcher": "YES",
        "recommendations": "Dust to be cleaned",
    }
    req.update(overrides)
    return req


def find(**overrides):
    args = dict(department=None, category=None, compliance_status=None,
                inspection_start_date=None, inspection_end_date=None,
                target_start_date=None, target_end_date=None,
                updated_on=None, page=0, size=25)
    args.update(overrides)
    return service.find_observations(**args)


# ---------- duplicate detection / hash ----------

def test_duplicate_observation_raises(app, uploads):
    service.create_observation(make_request(), [], [])
    with pytest.raises(DataIntegrityError, match="Observation already exists"):
        service.create_observation(make_request(location="  ch-4 "), [], [])
    assert db.session.query(InspectionObservation).count() == 1


def test_hash_matches_spring_format(app):
    expected = hashlib.sha256(b"2025-05-01|bf|ch-4|dust accumulation").hexdigest()
    assert service.observation_hash(make_request()) == expected


# ---------- create ----------

def test_create_maps_fields_and_flags(app, uploads):
    resp = service.create_observation(make_request(), [], [])
    entity = db.session.get(InspectionObservation, uuid.UUID(resp["observationId"]))

    assert entity.inspection_date == date(2025, 5, 1)
    assert entity.category == "GENERAL INSPECTION"
    assert entity.department == "BF"
    assert entity.sub_department == "BF-3"
    assert entity.location == "CH-4"
    assert entity.observation == "Dust accumulation"
    assert entity.compliance_status == "NOT COMPLIED"
    assert entity.target_date == date(2025, 5, 10)
    assert entity.is_deleted is False
    assert entity.inspection_photo_url == []
    # no photos -> nothing uploaded, status completes like the old consumer
    assert uploads == []
    assert resp["photoUploadStatus"] == "UPLOAD_COMPLETE"


def test_create_uploads_photos(app, uploads):

    photo = FileStorage(io.BytesIO(b"fake-image-bytes"), filename="inspection1.jpg")
    resp = service.create_observation(make_request(), [photo], [])

    assert uploads == [["inspection1.jpg"]]
    assert resp["observationPhotoUrl"] == ["https://res.cloudinary.com/demo/inspection1.jpg"]
    assert resp["compliedPhotoUrl"] == []


def test_file_too_large_marks_status(app, monkeypatch):
    def too_large(files):
        raise Exception("File size too large. Got 12000000. Maximum is 10485760.")

    monkeypatch.setattr("app.photo_upload.upload_files", too_large)
    resp = service.create_observation(make_request(), ["x"], [])
    assert resp["photoUploadStatus"] == "UPLOAD_FAILED_FILE_TOO_LARGE"


def test_other_upload_error_marks_failed_but_keeps_record(app, monkeypatch):
    def boom(files):
        raise Exception("network down")

    monkeypatch.setattr("app.photo_upload.upload_files", boom)
    resp = service.create_observation(make_request(), ["x"], [])
    assert resp["photoUploadStatus"] == "UPLOAD_FAILED"
    assert db.session.query(InspectionObservation).count() == 1


# ---------- update ----------

def test_update_appends_photos_and_updates_fields(app, uploads, monkeypatch):
    created = service.create_observation(make_request(), [], [])
    oid = uuid.UUID(created["observationId"])

    monkeypatch.setattr("app.photo_upload.upload_files", lambda files: [f"url-{f}" for f in files])
    service.update_observation(oid, make_request(location="CH-5"), ["a"], [])
    resp = service.update_observation(oid, make_request(location="CH-5"), ["b"], ["c"])

    assert resp["location"] == "CH-5"
    assert resp["observationPhotoUrl"] == ["url-a", "url-b"]
    assert resp["compliedPhotoUrl"] == ["url-c"]


def test_update_missing_raises(app, uploads):
    with pytest.raises(ResourceNotFoundError, match="Observation Not Found"):
        service.update_observation(uuid.uuid4(), make_request(), [], [])


# ---------- find ----------

def seed():
    rows = [
        make_request(department="BF", category="SAFETY WALK", compliance_status="COMPLIED",
                     inspection_date=date(2024, 1, 10), target_date=date(2024, 2, 5), observation="a"),
        make_request(department="CED", category="SAFETY WALK", compliance_status="NOT COMPLIED",
                     inspection_date=date(2024, 1, 20), target_date=date(2024, 3, 1), observation="b"),
        make_request(department="GU", category="NIGHT INSPECTION", compliance_status="GOOD POINT",
                     inspection_date=date(2024, 2, 15), target_date=None, observation="c"),
    ]
    for r in rows:
        service.create_observation(r, [], [])


def test_find_no_filters_returns_all_in_insertion_order(app, uploads):
    seed()
    result = find()
    assert [r["observation"] for r in result["content"]] == ["a", "b", "c"]
    assert result["page"] == {"size": 25, "number": 0, "totalElements": 3, "totalPages": 1}


def test_find_filters(app, uploads):
    seed()
    assert len(find(department=["BF", "GU"])["content"]) == 2
    assert len(find(category=["SAFETY WALK"])["content"]) == 2
    assert len(find(compliance_status=["GOOD POINT"])["content"]) == 1
    assert len(find(inspection_start_date=date(2024, 1, 15))["content"]) == 2
    assert len(find(inspection_end_date=date(2024, 1, 15))["content"]) == 1
    assert len(find(target_start_date=date(2024, 2, 10))["content"]) == 1
    assert len(find(target_end_date=date(2024, 2, 10))["content"]) == 1


def test_find_excludes_deleted(app, uploads):
    seed()
    db.session.query(InspectionObservation).filter_by(observation="a").update({"is_deleted": True})
    db.session.commit()
    assert find()["page"]["totalElements"] == 2


def test_find_page_metadata(app, uploads):
    for i in range(23):
        service.create_observation(make_request(observation=f"obs {i}"), [], [])
    result = find(page=1, size=5)
    assert len(result["content"]) == 5
    assert result["content"][0]["observation"] == "obs 5"
    assert result["page"] == {"size": 5, "number": 1, "totalElements": 23, "totalPages": 5}


def test_find_empty(app):
    result = find()
    assert result["content"] == []
    assert result["page"]["totalElements"] == 0
    assert result["page"]["totalPages"] == 0
