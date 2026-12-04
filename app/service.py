import hashlib
import logging
import math

import sqlalchemy as sa

from . import photo_upload
from .errors import DataIntegrityError, ResourceNotFoundError
from .extensions import db
from .models import InspectionObservation, utcnow

log = logging.getLogger(__name__)

REQUEST_FIELDS = (
    "inspection_date", "category", "department", "sub_department", "location",
    "observation", "compliance_status", "target_date", "discussed_with",
    "to_be_included_in_dispatcher", "recommendations",
)


def observation_hash(req):
    """Used to stop duplicate entries."""
    raw = "{}|{}|{}|{}".format(
        req["inspection_date"].isoformat(),
        (req["department"] or "").strip().lower(),
        (req["location"] or "").strip().lower(),
        (req["observation"] or "").strip().lower(),
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _apply_request(entity, req, hash_):
    for field in REQUEST_FIELDS:
        setattr(entity, field, req[field])
    entity.photo_upload_status = photo_upload.PENDING_UPLOAD
    entity.is_deleted = False
    entity.observation_hash = hash_


def create_observation(req, inspection_photos, complied_photos):
    hash_ = observation_hash(req)
    exists = db.session.scalar(
        sa.select(sa.exists().where(InspectionObservation.observation_hash == hash_))
    )
    if exists:
        raise DataIntegrityError("Observation already exists")

    entity = InspectionObservation()
    _apply_request(entity, req, hash_)
    entity.inspection_photo_url = []
    entity.complied_photo_url = []
    entity.created_at = entity.updated_at = utcnow()  # same value on first insert
    db.session.add(entity)
    db.session.commit()

    _upload_photos(entity, inspection_photos, complied_photos)
    return to_response(entity)


def update_observation(observation_id, req, inspection_photos, complied_photos):
    hash_ = observation_hash(req)
    entity = db.session.get(InspectionObservation, observation_id)
    if entity is None:
        raise ResourceNotFoundError("Observation Not Found")

    _apply_request(entity, req, hash_)
    db.session.commit()

    _upload_photos(entity, inspection_photos, complied_photos)
    return to_response(entity)


def _upload_photos(entity, inspection_photos, complied_photos):
    """Upload photos and append their URLs. Upload failures don't fail the request;
    they are recorded in photo_upload_status, as the async consumer used to do."""
    try:
        inspection_urls = photo_upload.upload_files(inspection_photos) if inspection_photos else []
        complied_urls = photo_upload.upload_files(complied_photos) if complied_photos else []
        # Reassign (not append in place) so SQLAlchemy sees the JSON change
        entity.inspection_photo_url = list(entity.inspection_photo_url or []) + inspection_urls
        entity.complied_photo_url = list(entity.complied_photo_url or []) + complied_urls
        entity.photo_upload_status = photo_upload.UPLOAD_COMPLETE
        log.info("Photo upload complete for inspection id = %s", entity.observation_id)
    except Exception as e:
        if "File size too large" in str(e):
            log.error("Photo too large for inspection id = %s, marking as failed: %s",
                      entity.observation_id, e)
            entity.photo_upload_status = photo_upload.UPLOAD_FAILED_FILE_TOO_LARGE
        else:
            log.exception("Photo upload failed for inspection id = %s", entity.observation_id)
            entity.photo_upload_status = photo_upload.UPLOAD_FAILED
    db.session.commit()


def find_observations(department, category, compliance_status,
                      inspection_start_date, inspection_end_date,
                      target_start_date, target_end_date,
                      updated_on, page, size):
    # updated_on is accepted for API compatibility but, as in the Spring version, not used
    m = InspectionObservation
    conditions = [m.is_deleted.is_(False)]
    # Empty lists mean "no filter"
    if department:
        conditions.append(m.department.in_(department))
    if category:
        conditions.append(m.category.in_(category))
    if compliance_status:
        conditions.append(m.compliance_status.in_(compliance_status))
    if inspection_start_date:
        conditions.append(m.inspection_date >= inspection_start_date)
    if inspection_end_date:
        conditions.append(m.inspection_date <= inspection_end_date)
    if target_start_date:
        conditions.append(m.target_date >= target_start_date)
    if target_end_date:
        conditions.append(m.target_date <= target_end_date)

    total = db.session.scalar(sa.select(sa.func.count()).select_from(m).where(*conditions))
    rows = db.session.scalars(
        sa.select(m).where(*conditions)
        # Insertion order, which is what Postgres returned for the unsorted Spring query
        .order_by(m.created_at, m.observation_id)
        .limit(size).offset(page * size)
    ).all()

    # Same shape as Spring Data's PagedModel (VIA_DTO) serialization
    return {
        "content": [to_response(r) for r in rows],
        "page": {
            "size": size,
            "number": page,
            "totalElements": total,
            "totalPages": math.ceil(total / size) if size else 0,
        },
    }


def _iso_instant(dt):
    return dt.isoformat() + "Z" if dt else None


def _iso_date(d):
    return d.isoformat() if d else None


def _str(v):
    return str(v) if v is not None else None


def to_response(e):
    return {
        "observationId": _str(e.observation_id),
        "userId": _str(e.user_id),
        "inspectionDate": _iso_date(e.inspection_date),
        "category": e.category,
        "department": e.department,
        "subDepartment": e.sub_department,
        "location": e.location,
        "observation": e.observation,
        "complianceStatus": e.compliance_status,
        "targetDate": _iso_date(e.target_date),
        "discussedWith": e.discussed_with,
        "observationPhotoUrl": e.inspection_photo_url,
        "compliedPhotoUrl": e.complied_photo_url,
        "photoUploadStatus": e.photo_upload_status,
        "toBeIncludedInDispatcher": e.to_be_included_in_dispatcher,
        "recommendations": e.recommendations,
        "createdAt": _iso_instant(e.created_at),
        "updatedAt": _iso_instant(e.updated_at),
    }
