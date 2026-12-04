import os


class Config:
    # e.g. mysql+pymysql://USER:PASSWORD@USER.mysql.pythonanywhere-services.com/USER$inspection
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///inspection.db")
    SQLALCHEMY_ENGINE_OPTIONS = {
        # PythonAnywhere's MySQL drops idle connections after ~300s
        "pool_recycle": 280,
        "pool_pre_ping": True,
    }

    CLOUDINARY_CLOUD_NAME = os.environ.get("CLOUDINARY_CLOUD_NAME")
    CLOUDINARY_API_KEY = os.environ.get("CLOUDINARY_API_KEY")
    CLOUDINARY_API_SECRET = os.environ.get("CLOUDINARY_API_SECRET")
    CLOUDINARY_ASSET_FOLDER = os.environ.get("CLOUDINARY_ASSET_FOLDER", "test")

    # Same limits as spring.servlet.multipart
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024
    MAX_FILE_SIZE = 20 * 1024 * 1024

    CORS_ORIGINS = [
        "http://localhost:5173",
        "https://www.sailbslsafety.in",
        "https://sailbslsafety.vercel.app",  # production frontend
        "http://localhost:3000",  # local dev
    ]
