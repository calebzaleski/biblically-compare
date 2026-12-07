import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI

from .dependencies import require_api_key
from .routers import admin, lexicon, passages, quiz, search, translations
from .services import search as search_service

# Run locally: fastapi dev app/main.py
#
# Layout: main.py = creates the app and plugs in the routers.
#         routers/ = HTTP endpoints only (validation, logging, error -> HTTP 400).
#         services/ = the logic behind them (see "REQUEST FLOW" in services/passages.py).
#         database.py = every db connection. dependencies.py = the API key check.
logger = logging.getLogger("server")
logging.basicConfig(filename='main.log', level=logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
ch = logging.StreamHandler()
ch.setLevel(logging.INFO)
ch.setFormatter(formatter)
logger.addHandler(ch)

# Every endpoint requires the X-API-Key header (dependencies.require_api_key).
@asynccontextmanager
async def lifespan(app):
    # Load the Hebrew/Greek word notes before taking requests, so no search waits for it.
    # Skipped when the dbs aren't there (e.g. the Docker build's test run).
    try:
        search_service.word_notes()
        logger.info("Loaded Hebrew/Greek word notes for search")
    except Exception as e:
        logger.error(f"Couldn't preload word notes, first search will load them: {e}")
    yield


app = FastAPI(docs_url=None, redoc_url=None, dependencies=[Depends(require_api_key)], lifespan=lifespan)

app.include_router(search.router)
app.include_router(passages.router)
app.include_router(translations.router)
app.include_router(admin.router)
app.include_router(quiz.router)
app.include_router(lexicon.router)
