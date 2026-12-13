"""Cloudinary uploads.

The Spring version saved photos to disk and handed them to a RabbitMQ consumer.
PythonAnywhere's free tier has no message broker or background workers, so the
photos are uploaded to Cloudinary synchronously, straight from the request.
"""
import logging

import cloudinary
import cloudinary.uploader
import cloudinary.utils
from flask import current_app

log = logging.getLogger(__name__)

PENDING_UPLOAD = "PENDING_UPLOAD"
UPLOAD_COMPLETE = "UPLOAD_COMPLETE"
UPLOAD_FAILED_FILE_TOO_LARGE = "UPLOAD_FAILED_FILE_TOO_LARGE"
UPLOAD_FAILED = "UPLOAD_FAILED"


def init_cloudinary(app):
    cloudinary.config(
        cloud_name=app.config["CLOUDINARY_CLOUD_NAME"],
        api_key=app.config["CLOUDINARY_API_KEY"],
        api_secret=app.config["CLOUDINARY_API_SECRET"],
        secure=True,
    )
    proxy = app.config["CLOUDINARY_API_PROXY"]
    if proxy:
        cloudinary.config(api_proxy=proxy)
        # The uploader builds its HTTP client once, at import time, so rebuild it
        # now that the proxy is configured
        cloudinary.uploader._http = cloudinary.utils.get_http_connector(
            cloudinary.config(), cloudinary.CERT_KWARGS
        )
        log.info("Cloudinary uploads will go through proxy %s", proxy)


def upload_files(files):
    """Upload werkzeug FileStorage objects and return their secure URLs."""
    urls = []
    for f in files:
        result = cloudinary.uploader.upload(
            f.stream,
            filename=f.filename,
            asset_folder=current_app.config["CLOUDINARY_ASSET_FOLDER"],
            use_filename=True,
            unique_filename=True,
        )
        urls.append(result["secure_url"])
    return urls
