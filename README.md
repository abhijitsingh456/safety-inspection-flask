# bsl-safety-inspection (Flask)

A Flask port of the Spring Boot `inspection` service. It is built to run on a free
PythonAnywhere account. The API matches the Spring version, so the frontend works
unchanged apart from `VITE_API_BASE_URL`.

| Method | Path | Body / params |
|---|---|---|
| `POST` | `/api/v1/inspection/` | multipart: `observation` (JSON), `inspection_photos[]`, `complied_photos[]` → 201 |
| `PUT` | `/api/v1/inspection/<uuid>` | same as POST → 201 (new photos are appended) |
| `GET` | `/api/v1/inspection/` | `department`, `category`, `complianceStatus` (repeat or comma-separate), `inspectionStartDate`, `inspectionEndDate`, `targetStartDate`, `targetEndDate`, `page` (0), `size` (25) → `{content, page:{size, number, totalElements, totalPages}}` |

## Differences from the Spring version

PythonAnywhere's free tier has no Postgres, no RabbitMQ, no background workers, and
no outbound connections except to allow-listed HTTP(S) sites. That forced these changes:

- **Database:** MySQL instead of Postgres. Photo URL arrays (`TEXT[]`) are stored as
  JSON columns. The `CHECK` constraints for category, department and compliance status
  are kept.
- **Photo uploads:** no RabbitMQ. Photos go to Cloudinary during the request.
  The record is saved first. If the upload fails, the record is kept and
  `photoUploadStatus` becomes `UPLOAD_FAILED_FILE_TOO_LARGE` (as before) or
  `UPLOAD_FAILED` (in the Spring version these were retried, then dead-lettered).
- **Migrations:** `flask init-db` (SQLAlchemy `create_all`) replaces Flyway.
- **Errors:** bad input (a missing required field, a malformed date, a bad page
  number) returns 400. The Spring version returned 500 "Unexpected Error" for these.
  Files over 20 MB, or requests over 50 MB, return 413.
- **Ordering:** search results are sorted by `created_at`. Postgres returned
  unsorted rows in insertion order. MySQL would return them in random UUID order.
- **Actuator/Prometheus:** removed.

## Local development

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env        # fill in Cloudinary; leave DATABASE_URL unset to use SQLite
flask --app wsgi init-db
python wsgi.py              # http://localhost:8080
pytest
```

## Deploying to PythonAnywhere (free)

1. **Code:** open a Bash console on PythonAnywhere:
   ```bash
   git clone <your-repo-url> ~/inspection-flask
   cd ~/inspection-flask
   mkvirtualenv --python=python3.13 inspection
   pip install -r requirements.txt
   ```
2. **Database:** on the **Databases** tab, set a MySQL password and create a
   database named `inspection`. Its full name will be `YOURUSER$inspection`.
3. **Config:** `cp .env.example .env`, then edit `.env` to set `DATABASE_URL`
   (host `YOURUSER.mysql.pythonanywhere-services.com`) and the Cloudinary keys.
   Then run:
   ```bash
   flask --app wsgi init-db
   ```
4. **Web app:** on the **Web** tab, click Add a new web app → Manual configuration →
   Python 3.13. Then:
   - Virtualenv: `/home/YOURUSER/.virtualenvs/inspection`
   - Open the WSGI configuration file, replace its contents with the following, and reload:
     ```python
     import sys
     sys.path.insert(0, "/home/YOURUSER/inspection-flask")
     from wsgi import app as application
     ```
5. **Frontend:** set `VITE_API_BASE_URL=https://YOURUSER.pythonanywhere.com` and redeploy.
   If the frontend is served from a domain other than the ones listed under
   `CORS_ORIGINS` in `app/config.py`, add it there.

Logs are linked from the Web tab (error log and server log).

Free-tier notes: you must click "Run until 3 months from today" on the Web tab
every 3 months or the app is disabled. Outbound HTTP is limited to an allow-list.
Cloudinary's API is normally on it. If uploads fail with a proxy or connection
error, check https://www.pythonanywhere.com/whitelist/.

## Moving existing data from Postgres

See `scripts/migrate_data.py`. First, export to JSON from any machine that can reach
the old Postgres. Then upload the JSON file through the Files tab and import it on
PythonAnywhere:

```bash
# where Postgres is reachable
pip install psycopg2-binary
python scripts/migrate_data.py export postgresql://USER:PASS@HOST:5432/inspection_db observations.json
# on PythonAnywhere
python scripts/migrate_data.py import observations.json
```

The import skips rows whose ID already exists, so it is safe to run more than once.
