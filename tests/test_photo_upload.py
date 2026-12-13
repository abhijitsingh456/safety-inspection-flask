import cloudinary
import cloudinary.uploader
from urllib3 import ProxyManager

from app import create_app


def test_proxy_is_applied_to_uploader(monkeypatch):
    monkeypatch.setattr(cloudinary.uploader, "_http", cloudinary.uploader._http)
    monkeypatch.setattr(cloudinary.config(), "api_proxy", None, raising=False)

    create_app({"SQLALCHEMY_DATABASE_URI": "sqlite://",
                "CLOUDINARY_API_PROXY": "http://proxy.server:3128"})

    http = cloudinary.uploader._http
    assert isinstance(http, ProxyManager)
    assert http.proxy.host == "proxy.server"
    assert http.proxy.port == 3128
