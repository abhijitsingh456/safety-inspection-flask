import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from sqlalchemy.dialects import mysql

from .extensions import db

CATEGORIES = (
    "GENERAL INSPECTION",
    "SAFETY MONITORING",
    "AUDIO VISUAL INSPECTION",
    "CENTRAL CABLE GALLERY INSPECTION",
    "CONVEYOR GALLERY INSPECTION",
    "EOT CRANE INSPECTION",
    "ILLUMINATION INSPECTION",
    "NIGHT INSPECTION",
    "RAIL ROAD CROSSING INSPECTION",
    "LOCOMOTIVE INSPECTION",
    "SAFETY WALK",
    "DLSIC",
    "SAC",
)

DEPARTMENTS = (
    "BF", "CED", "CME", "CMM", "CO&CC", "CRM-1&2", "CRM-3", "DNW", "EMD", "GU",
    "HRCF", "HSM", "I&A", "MRD", "PROJECTS", "RCL", "RED", "RGBS", "RMHP", "RMP",
    "SHOPS & FOUNDRY", "SMS NEW", "SMS-2 & CCS", "SP", "TBS", "TRAFFIC", "WMD", "OTHERS",
)

COMPLIANCE_STATUSES = ("COMPLIED", "NOT COMPLIED", "GOOD POINT", "NOT APPLICABLE")


def _in_list(column, values):
    quoted = ", ".join("'" + v.replace("'", "''") + "'" for v in values)
    return f"{column} IN ({quoted})"


def utcnow():
    # Stored as naive UTC because MySQL DATETIME has no timezone
    return datetime.now(timezone.utc).replace(tzinfo=None)


# Microsecond precision on MySQL (its default DATETIME drops fractions)
Timestamp = sa.DateTime().with_variant(mysql.DATETIME(fsp=6), "mysql")


class InspectionObservation(db.Model):
    __tablename__ = "inspection_observation"
    __table_args__ = (
        sa.CheckConstraint(_in_list("category", CATEGORIES), name="chk_category"),
        sa.CheckConstraint(_in_list("department", DEPARTMENTS), name="chk_department"),
        sa.CheckConstraint(_in_list("compliance_status", COMPLIANCE_STATUSES), name="chk_compliance_status"),
        sa.Index("idx_inspection_observation_date", "inspection_date"),
        sa.Index("idx_inspection_observation_category", "category"),
        sa.Index("idx_inspection_observation_department", "department"),
        sa.Index("idx_inspection_observation_isDeleted", "is_deleted"),
        sa.Index("idx_inspection_observation_hash", "observation_hash"),
    )

    observation_id = sa.Column(sa.Uuid, primary_key=True, default=uuid.uuid4)
    user_id = sa.Column(sa.Uuid)
    inspection_date = sa.Column(sa.Date, nullable=False)
    category = sa.Column(sa.String(100), nullable=False)
    department = sa.Column(sa.String(50), nullable=False)
    sub_department = sa.Column(sa.String(255))
    location = sa.Column(sa.String(255))
    observation = sa.Column(sa.Text)
    compliance_status = sa.Column(sa.String(50))
    target_date = sa.Column(sa.Date)
    to_be_included_in_dispatcher = sa.Column(sa.String(255))
    recommendations = sa.Column(sa.Text)
    discussed_with = sa.Column(sa.String(255))
    # Postgres TEXT[] in the Spring version; JSON works on MySQL and SQLite
    inspection_photo_url = sa.Column(sa.JSON, default=list)
    complied_photo_url = sa.Column(sa.JSON, default=list)
    photo_upload_status = sa.Column(sa.String(50))
    is_deleted = sa.Column(sa.Boolean, default=False)
    created_at = sa.Column(Timestamp, nullable=False, default=utcnow)
    updated_at = sa.Column(Timestamp, default=utcnow, onupdate=utcnow)
    observation_hash = sa.Column(sa.String(255))
