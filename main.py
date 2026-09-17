from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker
import logging
import os
import evaluate
import fastapi
import schema
import helper
import quiz

# fastapi dev main.py
logger = logging.getLogger("server")
logging.basicConfig(filename='main.log', level=logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
ch = logging.StreamHandler()
ch.setLevel(logging.INFO)
ch.setFormatter(formatter)
logger.addHandler(ch)

DATA_DIR = os.environ.get("DATA_DIR", ".")
kjv = sessionmaker(bind=create_engine(f'sqlite:///{os.path.join(DATA_DIR, "kjv.db")}'))()
hebrew = sessionmaker(bind=create_engine(f'sqlite:///{os.path.join(DATA_DIR, "hebrew.db")}'))()
greek = sessionmaker(bind=create_engine(f'sqlite:///{os.path.join(DATA_DIR, "greek.db")}'))()

app = fastapi.FastAPI(dependencies=[fastapi.Depends(helper.require_api_key)])
app = FastAPI(docs_url=None, redoc_url=None)


@app.post("/search_def", response_model=schema.SearchResponse)
def search(string):
    try:
        response = evaluate.search_def(string)
    except Exception as e:
        logger.error(e)
        raise fastapi.HTTPException(status_code=400, detail=str(e))
    logger.info(f"/search_def: {string}")
    return response

@app.post("/search_content_strict", response_model=schema.ContentSearchResponse)
def search_this(string):
    try:
        response = evaluate.search_content_strict(string)
    except Exception as e:
        logger.error(e)
        raise fastapi.HTTPException(status_code=400,detail=str(e))
    logger.info(f"/search_content_strict: {string}")
    return response


@app.post("/search_content_loose", response_model=schema.ContentSearchResponse)
def search_this(string):
    try:
        response = evaluate.search_content_loose(string)
    except Exception as e:
        logger.error(e)
        raise fastapi.HTTPException(status_code=400,detail=str(e))
    logger.info(f"/search_content_loose: {string}")
    return response

@app.post("/verse", response_model=schema.VerseResponse)
def get_verse(book, chapter, verse):
    kjv_v, hebrew_v, word_info = helper.fetch_verse_data(kjv, hebrew, greek, book, chapter, verse)
    responses = helper.build_verse_responses(kjv_v, hebrew_v, word_info)
    return responses[0] if responses else {'kjv': None, 'hebrew': None, 'wordinfo': []}

@app.post("/verses", response_model=list[schema.VerseResponse])
def get_verses(book, chapter, verse_s, verse_e):
    try:
        kjv_v, hebrew_v, word_info = helper.fetch_verse_data(kjv, hebrew, greek, book, chapter, verse_s, verse_e)
        return helper.build_verse_responses(kjv_v, hebrew_v, word_info)
    except Exception as e:
        logger.error(e)
        raise fastapi.HTTPException(status_code=400,detail=str(e))

@app.post("/chapter", response_model=list[schema.VerseResponse])
def get_chapter(book, chapter):
    kjv_v, hebrew_v, word_info = helper.fetch_verse_data(kjv, hebrew, greek, book, chapter)
    return helper.build_verse_responses(kjv_v, hebrew_v, word_info)

@app.post("/quiz")
def get_quiz():
    payload = quiz.autor_quiz()
    return payload


