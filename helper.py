import os
import secrets
import fastapi
from sqlalchemy import func
from dotenv import load_dotenv
from model import Book, Verse, WordInfo

load_dotenv()
API_KEY = os.environ["API_KEY"]


def fetch_verse_data(kjv_session, hebrew_session, book, chapter, verse_s=None, verse_e=None):
    book = book.lower()
    filters = [func.lower(Book.name) == book, Verse.chapter == chapter]
    if verse_s is not None:
        filters.append(Verse.verse.between(verse_s, verse_e if verse_e is not None else verse_s))

    kjv_v = kjv_session.query(Verse).join(Book).filter(*filters).order_by(Verse.verse).all()
    hebrew_v = hebrew_session.query(Verse).join(Book).filter(*filters).order_by(Verse.verse).all()
    word_info = (hebrew_session.query(WordInfo)
        .join(Verse, Verse.id == WordInfo.verse_id)
        .join(Book, Book.id == Verse.book_id)
        .filter(*filters)
        .order_by(WordInfo.position)
        .all())
    return kjv_v, hebrew_v, word_info


def build_verse_responses(kjv_v, hebrew_v, word_info):
    hebrew_by_verse = {v.verse: v for v in hebrew_v}
    word_info_by_verse_id = {}

    for wi in word_info:
        word_info_by_verse_id.setdefault(wi.verse_id, []).append(wi)

    result = []

    for kjv_verse in kjv_v:
        h_verse = hebrew_by_verse.get(kjv_verse.verse)
        wi_list = word_info_by_verse_id.get(h_verse.id, []) if h_verse else []
        result.append({'kjv': kjv_verse, 'hebrew': h_verse, 'wordinfo': wi_list})

    return result


def require_api_key(x_api_key: str = fastapi.Header(...)):
    if not secrets.compare_digest(x_api_key, API_KEY):
        raise fastapi.HTTPException(status_code=401, detail="Invalid API key")