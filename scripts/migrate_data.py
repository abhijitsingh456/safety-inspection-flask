"""Move existing observations from the Spring app's Postgres DB into this app's DB.

PythonAnywhere free accounts can't open connections to an external Postgres, so
this is done in two steps through a JSON file:

  1. Wherever the old Postgres is reachable (needs `pip install psycopg2-binary`):
       python scripts/migrate_data.py export postgresql://USER:PASS@HOST:5432/inspection_db observations.json

  2. On PythonAnywhere (upload observations.json first, .env must point at MySQL):
       python scripts/migrate_data.py import observations.json
"""
import json
import os
import sys
import uuid
from datetime import date, datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

COLUMNS = (
    "observation_id", "user_id", "inspection_date", "category", "department",
    "sub_department", "location", "observation", "compliance_status", "target_date",
    "to_be_included_in_dispatcher", "recommendations", "discussed_with",
    "inspection_photo_url", "complied_photo_url", "photo_upload_status",
    "is_deleted", "created_at", "updated_at", "observation_hash",
)


def _json_default(v):
    if isinstance(v, datetime):
        # TIMESTAMPTZ -> naive UTC, which is how this app stores timestamps
        return v.astimezone(timezone.utc).replace(tzinfo=None).isoformat()
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, uuid.UUID):
        return str(v)
    raise TypeError(f"Unserializable value {v!r}")


def export(pg_url, out_path):
    import sqlalchemy as sa

    engine = sa.create_engine(pg_url)
    with engine.connect() as conn:
        rows = conn.execute(sa.text(f"SELECT {', '.join(COLUMNS)} FROM inspection_observation")).mappings().all()
    with open(out_path, "w") as f:
        json.dump([dict(r) for r in rows], f, default=_json_default, indent=1)
    print(f"Exported {len(rows)} rows to {out_path}")


def import_(in_path):
    from dotenv import load_dotenv

    load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

    from app import create_app
    from app.extensions import db
    from app.models import InspectionObservation

    with open(in_path) as f:
        rows = json.load(f)

    app = create_app()
    with app.app_context():
        db.create_all()
        existing = {str(i) for i in db.session.scalars(db.select(InspectionObservation.observation_id))}
        added = 0
        for r in rows:
            if r["observation_id"] in existing:
                continue
            r["observation_id"] = uuid.UUID(r["observation_id"])
            r["user_id"] = uuid.UUID(r["user_id"]) if r["user_id"] else None
            for k in ("inspection_date", "target_date"):
                r[k] = date.fromisoformat(r[k]) if r[k] else None
            for k in ("created_at", "updated_at"):
                r[k] = datetime.fromisoformat(r[k]) if r[k] else None
            r["inspection_photo_url"] = r["inspection_photo_url"] or []
            r["complied_photo_url"] = r["complied_photo_url"] or []
            db.session.add(InspectionObservation(**r))
            added += 1
        db.session.commit()
    print(f"Imported {added} rows ({len(rows) - added} already present)")


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "export":
        export(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 3 and sys.argv[1] == "import":
        import_(sys.argv[2])
    else:
        print(__doc__)
        sys.exit(1)
