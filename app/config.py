import os

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Config:
    # Absolute path, so it doesn't depend on the web worker's working directory
    DATABASE_PATH = os.environ.get("DATABASE_PATH", os.path.join(PROJECT_ROOT, "instance", "inspection.db"))
    SQLALCHEMY_DATABASE_URI = "sqlite:///" + os.path.abspath(DATABASE_PATH)

    CLOUDINARY_CLOUD_NAME = os.environ.get("CLOUDINARY_CLOUD_NAME")
    CLOUDINARY_API_KEY = os.environ.get("CLOUDINARY_API_KEY")
    CLOUDINARY_API_SECRET = os.environ.get("CLOUDINARY_API_SECRET")
    CLOUDINARY_ASSET_FOLDER = os.environ.get("CLOUDINARY_ASSET_FOLDER", "test")
    # Free PythonAnywhere accounts must go through their proxy (http://proxy.server:3128).
    # The Cloudinary SDK ignores HTTPS_PROXY, so pass it explicitly.
    CLOUDINARY_API_PROXY = (
        os.environ.get("CLOUDINARY_API_PROXY")
        or os.environ.get("HTTPS_PROXY")
        or os.environ.get("https_proxy")
    )

    # Same limits as spring.servlet.multipart
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024
    MAX_FILE_SIZE = 20 * 1024 * 1024

    CORS_ORIGINS = [
        "http://localhost:5173",
        "https://www.sailbslsafety.in",
        "https://sailbslsafety.vercel.app",  # production frontend
        "http://localhost:3000",  # local dev
    ]
