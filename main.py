from fastapi import FastAPI
from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker
import logging
import os
import subprocess
import sys
import evaluate
import fastapi
import schema
import helper
import quiz
import translations
lazy import esv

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

@app.post("/search_text_strict", response_model=schema.ContentSearchResponse)
def search_this(string, translation="kjv"):
    """Strict content search. esv -> ESV search API; other -> local translation db."""
    code = translation.lower()
    engine = None if code == "esv" else helper.resolve_translation(translation)["engine"]
    try:
        response = evaluate.search_content_strict(string, engine, code)
    except Exception as e:
        logger.error(e)
        raise fastapi.HTTPException(status_code=400,detail=str(e))
    logger.info(f"/search_text_strict: {string}")
    return response


@app.post("/search_text_loose", response_model=schema.ContentSearchResponse)
def search_this(string, translation="kjv"):
    """Loose content search. esv -> ESV search API; other -> local translation db."""
    code = translation.lower()
    engine = None if code == "esv" else helper.resolve_translation(translation)["engine"]
    try:
        response = evaluate.search_content_loose(string, engine, code)
    except Exception as e:
        logger.error(e)
        raise fastapi.HTTPException(status_code=400,detail=str(e))
    logger.info(f"/search_text_loose: {string}")
    return response

@app.post("/verse", response_model=schema.VerseResponse)
def get_verse(book, chapter: int, verse: int, translation="kjv"):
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
def get_verses(book, chapter: int, verse_s: int, verse_e: int, translation="kjv"):
    """Verse range in one chapter. Flow: helper.load_passage (see REQUEST FLOW in helper.py)."""
    try:
        return helper.load_passage(hebrew, greek, translation, book, chapter, verse_s, verse_e)
    except fastapi.HTTPException:
        raise
    except Exception:
        logger.exception("get_verses failed")
        raise fastapi.HTTPException(status_code=400, detail="Invalid request or unable to fetch verses")

@app.post("/chapter", response_model=list[schema.VerseResponse])
def get_chapter(book, chapter: int, translation="kjv"):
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

@app.post("/test")
def run_tests():
    """Run the pytest suite (tests/) against the live ESV API; needs ESV_KEY/API_KEY from env."""
    here = os.path.dirname(os.path.abspath(__file__))
    try:
        # subprocess, not in-process: pytest's import/assert hooks shouldn't run inside the server
        proc = subprocess.run([sys.executable, "-m", "pytest", "tests", "--color=no"],
                              cwd=here, capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        logger.error("/test timed out")
        raise fastapi.HTTPException(status_code=504, detail="Tests timed out after 120s")
    logger.info(f"/test: exit code {proc.returncode}")
    output = proc.stdout + proc.stderr
    for name in ("ESV_KEY", "API_KEY"):  # tracebacks can echo request headers/urls; never return the keys
        if os.environ.get(name):
            output = output.replace(os.environ[name], f"<{name}>")
    return {"passed": proc.returncode == 0, "exit_code": proc.returncode, "output": output}

@app.post("/quiz")
def get_quiz():
    """Generate a quiz payload (quiz.autor_quiz)."""
    payload = quiz.autor_quiz()
    return payload


