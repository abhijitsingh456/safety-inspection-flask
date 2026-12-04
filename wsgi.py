import os

from dotenv import load_dotenv

# Load .env from this directory (PythonAnywhere's web app doesn't read a shell profile)
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

from app import create_app  # noqa: E402

app = create_app()

if __name__ == "__main__":
    app.run(port=8080, debug=True)
