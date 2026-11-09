import logging

from fastapi import Depends, FastAPI

from .dependencies import require_api_key
from .routers import admin, passages, quiz, search, translations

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
app = FastAPI(docs_url=None, redoc_url=None, dependencies=[Depends(require_api_key)])

app.include_router(search.router)
app.include_router(passages.router)
app.include_router(translations.router)
app.include_router(admin.router)
app.include_router(quiz.router)
