from fastapi import FastAPI
from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker
import logging
import os
import evaluate
import fastapi
import schema
import helper
import quiz
import translations
import esv

# Run locally: fastapi dev main.py
#
# Layout: main.py = HTTP endpoints only (validation, logging, error -> HTTP 400).
#         helper.py = the data flow (see "REQUEST FLOW" comment there).
#         esv.py = ESV web API client. translations.py = registry of local-db translations.
logger = logging.getLogger("server")
logging.basicConfig(filename='main.log', level=logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
ch = logging.StreamHandler()
ch.setLevel(logging.INFO)
ch.setFormatter(formatter)
logger.addHandler(ch)

DATA_DIR = os.environ.get("DATA_DIR", ".")
# Original-language dbs (Hebrew OT / Greek NT); passed into helper.load_passage per request.
hebrew = sessionmaker(bind=create_engine(f'sqlite:///{os.path.join(DATA_DIR, "hebrew.db")}'))()
greek = sessionmaker(bind=create_engine(f'sqlite:///{os.path.join(DATA_DIR, "greek.db")}'))()

# Every endpoint requires the X-API-Key header (helper.require_api_key).
app = FastAPI(docs_url=None, redoc_url=None,dependencies=[fastapi.Depends(helper.require_api_key)])


@app.post("/search_def", response_model=schema.SearchResponse)
def search(string):
    """Search Hebrew/Greek word definitions (evaluate.search_def)."""
    try:
        response = evaluate.search_def(string)
    except Exception as e:
        logger.error(e)
        raise fastapi.HTTPException(status_code=400, detail=str(e))
    logger.info(f"/search_def: {string}")
    return response

@app.post("/search_content_strict", response_model=schema.ContentSearchResponse)
def search_this(string, translation="kjv"):
    """Strict content search in a local-db translation (ESV unsupported: no db)."""
    entry = helper.resolve_translation(translation)
    try:
        response = evaluate.search_content_strict(string, entry["engine"], translation.lower())
    except Exception as e:
        logger.error(e)
        raise fastapi.HTTPException(status_code=400,detail=str(e))
    logger.info(f"/search_content_strict: {string}")
    return response


@app.post("/search_content_loose", response_model=schema.ContentSearchResponse)
def search_this(string, translation="kjv"):
    """Loose content search in a local-db translation (ESV unsupported: no db)."""
    entry = helper.resolve_translation(translation)
    try:
        response = evaluate.search_content_loose(string, entry["engine"], translation.lower())
    except Exception as e:
        logger.error(e)
        raise fastapi.HTTPException(status_code=400,detail=str(e))
    logger.info(f"/search_content_loose: {string}")
    return response

@app.post("/verse", response_model=schema.VerseResponse)
def get_verse(book, chapter, verse, translation="kjv"):
    """One verse. Flow: helper.load_passage -> (esv.py | local db) -> build_verse_responses."""
    try:
        responses = helper.load_passage(hebrew, greek, translation, book, chapter, verse)
    except fastapi.HTTPException:
        raise
    except Exception:
        logger.exception("get_verse failed")
        raise fastapi.HTTPException(status_code=400, detail="Invalid request or unable to fetch verse")
    return responses[0] if responses else {'text': None, 'translation': translation.lower(), 'original': None, 'wordinfo': []}

@app.post("/verses", response_model=list[schema.VerseResponse])
def get_verses(book, chapter, verse_s, verse_e, translation="kjv"):
    """Verse range in one chapter. Flow: helper.load_passage (see REQUEST FLOW in helper.py)."""
    try:
        return helper.load_passage(hebrew, greek, translation, book, chapter, verse_s, verse_e)
    except fastapi.HTTPException:
        raise
    except Exception:
        logger.exception("get_verses failed")
        raise fastapi.HTTPException(status_code=400, detail="Invalid request or unable to fetch verses")

@app.post("/chapter", response_model=list[schema.VerseResponse])
def get_chapter(book, chapter, translation="kjv"):
    """Whole chapter. Flow: helper.load_passage (see REQUEST FLOW in helper.py)."""
    try:
        return helper.load_passage(hebrew, greek, translation, book, chapter)
    except fastapi.HTTPException:
        raise
    except Exception:
        logger.exception("get_chapter failed")
        raise fastapi.HTTPException(status_code=400, detail="Invalid request or unable to fetch chapter")


@app.post("/translations", response_model=list[schema.TranslationInfo])
def get_translations():
    """List local-db translations (translations.TRANSLATIONS)."""
    return translations.list_translations()

@app.post("/quiz")
def get_quiz():
    """Generate a quiz payload (quiz.autor_quiz)."""
    payload = quiz.autor_quiz()
    return payload


