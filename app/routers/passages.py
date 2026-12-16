import logging

import fastapi

from .. import database, schema
from ..services import passages

logger = logging.getLogger("server")
router = fastapi.APIRouter()


@router.post("/verse", response_model=schema.VerseResponse)
def get_verse(book, chapter: int, verse: int, translation="kjv"):
    """One verse. Flow: passages.load_passage -> (esv.py | local db) -> build_verse_responses."""
    try:
        with database.Hebrew() as hebrew, database.Greek() as greek:
            responses = passages.load_passage(hebrew, greek, translation, book, chapter, verse)
    except fastapi.HTTPException:
        raise
    except Exception:
        logger.exception("get_verse failed")
        raise fastapi.HTTPException(status_code=400, detail="Invalid request or unable to fetch verse")
    return responses[0] if responses else {'text': None, 'translation': translation.lower(), 'original': None, 'wordinfo': []}


@router.post("/verses", response_model=list[schema.VerseResponse])
def get_verses(book, chapter: int, verse_s: int, verse_e: int, translation="kjv"):
    """Verse range in one chapter. Flow: passages.load_passage (see REQUEST FLOW in services/passages.py)."""
    try:
        with database.Hebrew() as hebrew, database.Greek() as greek:
            return passages.load_passage(hebrew, greek, translation, book, chapter, verse_s, verse_e)
    except fastapi.HTTPException:
        raise
    except Exception:
        logger.exception("get_verses failed")
        raise fastapi.HTTPException(status_code=400, detail="Invalid request or unable to fetch verses")


@router.post("/chapter", response_model=list[schema.VerseResponse])
def get_chapter(book, chapter: int, translation="kjv"):
    """Whole chapter. Flow: passages.load_passage (see REQUEST FLOW in services/passages.py)."""
    try:
        with database.Hebrew() as hebrew, database.Greek() as greek:
            return passages.load_passage(hebrew, greek, translation, book, chapter)
    except fastapi.HTTPException:
        raise
    except Exception:
        logger.exception("get_chapter failed")
        raise fastapi.HTTPException(status_code=400, detail="Invalid request or unable to fetch chapter")
