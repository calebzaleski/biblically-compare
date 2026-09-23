import os
import secrets
import fastapi
from sqlalchemy import func
from dotenv import load_dotenv
from model import Book, Verse, WordInfo, GreekWordInfo

load_dotenv()
API_KEY = os.environ["API_KEY"]

NT_BOOKS = {
    "matthew", "mark", "luke", "john", "acts", "romans", "1 corinthians",
    "2 corinthians", "galatians", "ephesians", "philippians", "colossians",
    "1 thessalonians", "2 thessalonians", "1 timothy", "2 timothy", "titus",
    "philemon", "hebrews", "james", "1 peter", "2 peter", "1 john", "2 john",
    "3 john", "jude", "revelation",
}


def fetch_verse_data(translation_session, hebrew_session, greek_session, book, chapter, verse_s=None, verse_e=None):
    book = book.lower()
    is_nt = book in NT_BOOKS
    original_session = greek_session if is_nt else hebrew_session
    word_info_cls = GreekWordInfo if is_nt else WordInfo

    filters = [func.lower(Book.name) == book, Verse.chapter == chapter]
    if verse_s is not None:
        filters.append(Verse.verse.between(verse_s, verse_e if verse_e is not None else verse_s))


    if translation_session is not None:
        translation_v = translation_session.query(Verse).join(Book).filter(*filters).order_by(Verse.verse).all()
    else:
        translation_v = []

    original_v = original_session.query(Verse).join(Book).filter(*filters).order_by(Verse.verse).all()
    word_info = (original_session.query(word_info_cls)
        .join(Verse, Verse.id == word_info_cls.verse_id)
        .join(Book, Book.id == Verse.book_id)
        .filter(*filters)
        .order_by(word_info_cls.position)
        .all())
    return translation_v, original_v, word_info


def build_verse_responses(translation_v, original_v, word_info, translation):
    original_by_verse = {v.verse: v for v in original_v}
    word_info_by_verse_id = {}

    for wi in word_info:
        word_info_by_verse_id.setdefault(wi.verse_id, []).append(wi)

    result = []

    for text_verse in translation_v:
        h_verse = original_by_verse.get(text_verse.verse)
        wi_list = word_info_by_verse_id.get(h_verse.id, []) if h_verse else []
        result.append({'text': text_verse, 'translation': translation, 'original': h_verse, 'wordinfo': wi_list})

    return result


def require_api_key(x_api_key: str = fastapi.Header(...)):
    if not secrets.compare_digest(x_api_key, API_KEY):
        raise fastapi.HTTPException(status_code=401, detail="Invalid API key")