import logging

import fastapi

from .. import schema
from ..services import passages
from ..services import search as search_service

logger = logging.getLogger("server")
router = fastapi.APIRouter()


@router.post("/search_def", response_model=schema.SearchResponse)
def search(string):
    """Search Hebrew/Greek word definitions (services/search.py: search_def)."""
    try:
        response = search_service.search_def(string)
    except fastapi.HTTPException:
        raise
    except Exception as e:
        logger.error(e)
        raise fastapi.HTTPException(status_code=400, detail=str(e))
    logger.info(f"/search_def: {string}")
    return response


@router.post("/search_text_strict", response_model=schema.ContentSearchResponse)
def search_this(string, translation="kjv",book=None):
    """Strict content search. esv -> ESV search API; other -> local translation db."""
    code = translation.lower()
    engine = None if code == "esv" else passages.resolve_translation(translation)["engine"]
    try:
        response = search_service.search_content_strict(string, engine, code,book)
    except fastapi.HTTPException:
        raise
    except Exception as e:
        logger.error(e)
        raise fastapi.HTTPException(status_code=400, detail=str(e))
    logger.info(f"/search_text_strict: {string}")
    return response


@router.post("/search_text_loose", response_model=schema.ContentSearchResponse)
def search_this(string, translation="kjv",book=None):
    """Loose content search. esv -> ESV search API; other -> local translation db."""
    code = translation.lower()
    engine = None if code == "esv" else passages.resolve_translation(translation)["engine"]
    try:
        response = search_service.search_content_loose(string, engine, code, book)
    except fastapi.HTTPException:
        raise
    except Exception as e:
        logger.error(e)
        raise fastapi.HTTPException(status_code=400, detail=str(e))
    logger.info(f"/search_text_loose: {string}")
    return response
