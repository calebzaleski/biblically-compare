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

# fastapi dev main.py
logger = logging.getLogger("server")
logging.basicConfig(filename='main.log', level=logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
ch = logging.StreamHandler()
ch.setLevel(logging.INFO)
ch.setFormatter(formatter)
logger.addHandler(ch)

DATA_DIR = os.environ.get("DATA_DIR", ".")
hebrew = sessionmaker(bind=create_engine(f'sqlite:///{os.path.join(DATA_DIR, "hebrew.db")}'))()
greek = sessionmaker(bind=create_engine(f'sqlite:///{os.path.join(DATA_DIR, "greek.db")}'))()

app = FastAPI(docs_url=None, redoc_url=None,dependencies=[fastapi.Depends(helper.require_api_key)])


def resolve_translation(code: str) -> dict:
    try:
        return translations.resolve(code)
    except translations.TranslationNotSupportedError:
        raise fastapi.HTTPException(
            status_code=400,
            detail={"error_code": "TRANSLATION_NOT_SUPPORTED", "translation": code},
        )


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
def search_this(string, translation="kjv"):
    entry = resolve_translation(translation)
    try:
        response = evaluate.search_content_strict(string, entry["engine"], translation.lower())
    except Exception as e:
        logger.error(e)
        raise fastapi.HTTPException(status_code=400,detail=str(e))
    logger.info(f"/search_content_strict: {string}")
    return response


@app.post("/search_content_loose", response_model=schema.ContentSearchResponse)
def search_this(string, translation="kjv"):
    entry = resolve_translation(translation)
    try:
        response = evaluate.search_content_loose(string, entry["engine"], translation.lower())
    except Exception as e:
        logger.error(e)
        raise fastapi.HTTPException(status_code=400,detail=str(e))
    logger.info(f"/search_content_loose: {string}")
    return response

@app.post("/verse", response_model=schema.VerseResponse)
def get_verse(book, chapter, verse, translation="kjv"):
    entry = resolve_translation(translation)
    translation_v, original_v, word_info = helper.fetch_verse_data(entry["session"], hebrew, greek, book, chapter, verse)
    responses = helper.build_verse_responses(translation_v, original_v, word_info, translation.lower())
    return responses[0] if responses else {'text': None, 'translation': translation.lower(), 'original': None, 'wordinfo': []}

@app.post("/verses", response_model=list[schema.VerseResponse])
def get_verses(book, chapter, verse_s, verse_e, translation="kjv"):
    try:
        entry = resolve_translation(translation)
        translation_v, original_v, word_info = helper.fetch_verse_data(entry["session"], hebrew, greek, book, chapter, verse_s, verse_e)
        return helper.build_verse_responses(translation_v, original_v, word_info, translation.lower())
    except fastapi.HTTPException:
        raise
    except Exception as e:
        logger.error(e)
        raise fastapi.HTTPException(status_code=400,detail=str(e))

@app.post("/chapter", response_model=list[schema.VerseResponse])
def get_chapter(book, chapter, translation="kjv"):
    match translation.lower():
        case "kjv":
            entry = resolve_translation(translation)
            translation_v, original_v, word_info = helper.fetch_verse_data(entry["session"], hebrew, greek, book, chapter)
            return helper.build_verse_responses(translation_v, original_v, word_info, translation.lower())
        case "esv":
            translation_v = esv.get_chapter(book, chapter)
            x, original_v, word_info = helper.fetch_verse_data(None, hebrew, greek, book, chapter)
            return helper.build_verse_responses(translation_v, original_v, word_info, translation.lower())


@app.post("/translations", response_model=list[schema.TranslationInfo])
def get_translations():
    return translations.list_translations()

@app.post("/quiz")
def get_quiz():
    payload = quiz.autor_quiz()
    return payload


