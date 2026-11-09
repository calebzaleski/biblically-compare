import os
import secrets

import fastapi
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.environ["API_KEY"]


def require_api_key(x_api_key: str = fastapi.Header(...)):
    """App-wide dependency (see FastAPI(...) in app/main.py): every endpoint needs a valid X-API-Key header, else 401."""
    if not secrets.compare_digest(x_api_key, API_KEY):
        raise fastapi.HTTPException(status_code=401, detail="Invalid API key")
