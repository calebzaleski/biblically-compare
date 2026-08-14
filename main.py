from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker
import logging
import os
import evaluate
import fastapi
import schema
import helper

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

app = fastapi.FastAPI(dependencies=[fastapi.Depends(helper.require_api_key)])

@app.post("/search_def", response_model=schema.SearchResponse)
def search(string):
    try:
        response = evaluate.search_def(string)
    except Exception as e:
        logger.error(e)
        raise fastapi.HTTPException(status_code=400, detail=str(e))
    logger.info(f"/search_def: {string}")
    return response
@app.post("/search_content", response_model=schema.ContentSearchResponse)
def search_this(string):
    try:
        response = evaluate.search_content(string)
    except Exception as e:
        logger.error(e)
        raise fastapi.HTTPException(status_code=400,detail=str(e))
    logger.info(f"/search_content: {string}")
    return response
@app.post("/verse", response_model=schema.VerseResponse)
def get_verse(book, chapter, verse):
    kjv_v, hebrew_v, word_info = helper.fetch_verse_data(kjv, hebrew, book, chapter, verse)
    responses = helper.build_verse_responses(kjv_v, hebrew_v, word_info)
    return responses[0] if responses else {'kjv': None, 'hebrew': None, 'wordinfo': []}

@app.post("/verses", response_model=list[schema.VerseResponse])
def get_verses(book, chapter, verse_s, verse_e):
    try:
        kjv_v, hebrew_v, word_info = helper.fetch_verse_data(kjv, hebrew, book, chapter, verse_s, verse_e)
        return helper.build_verse_responses(kjv_v, hebrew_v, word_info)
    except Exception as e:
        logger.error(e)
        raise fastapi.HTTPException(status_code=400,detail=str(e))
@app.post("/chapter", response_model=list[schema.VerseResponse])
def get_chapter(book, chapter):
    kjv_v, hebrew_v, word_info = helper.fetch_verse_data(kjv, hebrew, book, chapter)
    return helper.build_verse_responses(kjv_v, hebrew_v, word_info)



# raw = get_verse('Ezra', 1, 2)
# payload = schema.VerseResponse.model_validate(raw)
# print(f"KJV: {payload.kjv.text}")
# print(f"Hebrew: {payload.hebrew.text}")
# for w in payload.wordinfo:
#     print(f"  {w.position}: {w.hebrew} ({w.transliteration}) - {w.gloss}")

