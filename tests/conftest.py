import pytest

from app import create_app
from app.extensions import db


@pytest.fixture
def app():
    app = create_app({"SQLALCHEMY_DATABASE_URI": "sqlite://", "SQLALCHEMY_ENGINE_OPTIONS": {}})
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def uploads(monkeypatch):
    """Replace Cloudinary with a fake that records filenames and returns URLs."""
    calls = []

    def fake_upload(files):
        names = [f.filename for f in files]
        calls.append(names)
        return [f"https://res.cloudinary.com/demo/{n}" for n in names]

    monkeypatch.setattr("app.photo_upload.upload_files", fake_upload)
    return calls
