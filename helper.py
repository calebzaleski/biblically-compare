import os
import secrets
import fastapi
from sqlalchemy import func
from dotenv import load_dotenv
from model import Book, Verse, WordInfo, GreekWordInfo
import esv
import translations

load_dotenv()
API_KEY = os.environ["API_KEY"]

NT_BOOKS = {
    "matthew", "mark", "luke", "john", "acts", "romans", "1 corinthians",
    "2 corinthians", "galatians", "ephesians", "philippians", "colossians",
    "1 thessalonians", "2 thessalonians", "1 timothy", "2 timothy", "titus",
    "philemon", "hebrews", "james", "1 peter", "2 peter", "1 john", "2 john",
    "3 john", "jude", "revelation",
}

# Book names that differ between sources, mapped to the name we return.
# hebrew.db (and the ESV API) say "Psalm"; kjv.db says "Psalms", which is the full name.
# The dbs are deliberately left as-is (prod copies live on the server), so the code bridges them:
#   - fetch_verse_data matches either spelling (book_name_variants)
#   - evaluate._content_response renames hebrew.db's rows before merging with the translation
#   - evaluate.search_def renames hebrew.db's rows in its results
#   - esv.search renames ESV references
BOOK_NAME_FIXES = {"Psalm": "Psalms"}


def book_name_variants(book: str) -> set[str]:
    """Every lowercase spelling of `book` used across the dbs, e.g. "psalm" -> {"psalm", "psalms"}."""
    book = book.lower()
    variants = {book}
    for alt, canonical in BOOK_NAME_FIXES.items():
        if book in (alt.lower(), canonical.lower()):
            variants |= {alt.lower(), canonical.lower()}
    return variants


# =====================================================================
# REQUEST FLOW for /verse, /verses, /chapter  (read top to bottom)
#
#   main.py endpoint
#     -> helper.load_passage(...)               one entry point for every translation
#          1. get translation text:
#               esv   -> esv.get_chapter / get_verse / get_verses   (ESV web API, list[schema.Verse])
#               other -> resolve_translation() -> fetch_verse_data  (local <code>.db)
#          2. fetch_verse_data(...)               Hebrew/Greek verses + word info (local db)
#          3. build_verse_responses(...)          zip the three together by verse number
#     <- list of {'text','translation','original','wordinfo'}  (schema.VerseResponse)
#
# Errors: anything raised below bubbles up to the endpoint in main.py, which logs it and
# returns a generic 400 (HTTPException from resolve_translation is passed through as-is).
# =====================================================================


def resolve_translation(code: str) -> dict:
    """Look up a translation code (e.g. "kjv") in translations.TRANSLATIONS.

    Returns the entry dict ({"label", "engine", "session"}).
    Raises HTTP 400 TRANSLATION_NOT_SUPPORTED if the code is unknown. Note "esv" is NOT in
    that registry (it has no db), so only load_passage handles it; search endpoints reject it.
    """
    try:
        return translations.resolve(code)
    except translations.TranslationNotSupportedError:
        raise fastapi.HTTPException(
            status_code=400,
            detail={"error_code": "TRANSLATION_NOT_SUPPORTED", "translation": code},
        )


def load_passage(hebrew_session, greek_session, translation, book, chapter, verse_s=None, verse_e=None):
    """Entry point used by /verse, /verses and /chapter. Returns the list for VerseResponse.

    Which passage is fetched depends on the verse args:
      verse_s None             -> whole chapter
      verse_s only             -> single verse
      verse_s and verse_e      -> inclusive verse range (one chapter)

    Source of the translation text depends on `translation`:
      "esv"  -> ESV web API via esv.py (no local db, so fetch_verse_data gets session None
                and only returns the Hebrew/Greek side)
      other  -> local sqlite db from the translations registry (see resolve_translation)
    """
    code = translation.lower()
    if code == "esv":
        # Step 1: translation text from the ESV API
        if verse_s is None:
            translation_v = esv.get_chapter(book, chapter)
        elif verse_e is None:
            translation_v = esv.get_verse(book, chapter, verse_s)
        else:
            translation_v = esv.get_verses(book, chapter, verse_s, verse_e)
        # Step 2: original-language data only (translation_v from the db is [] and ignored)
        _, original_v, word_info = fetch_verse_data(None, hebrew_session, greek_session, book, chapter, verse_s, verse_e)
    else:
        # Steps 1+2 together: translation text + original-language data, all from local dbs
        entry = resolve_translation(translation)
        translation_v, original_v, word_info = fetch_verse_data(entry["session"], hebrew_session, greek_session, book, chapter, verse_s, verse_e)
    # Step 3: line them up by verse number
    return build_verse_responses(translation_v, original_v, word_info, code)


def fetch_verse_data(translation_session, hebrew_session, greek_session, book, chapter, verse_s=None, verse_e=None):
    """Query the local dbs for one passage. Returns (translation_v, original_v, word_info).

    translation_session: session for the translation db, or None for API-backed translations
                         (ESV) -- then translation_v is returned as [].
    The original language is picked from the book: NT books -> greek db, otherwise hebrew db.
    Verse filter: verse_s None = whole chapter; verse_s (+ optional verse_e) = that verse/range.
    word_info rows are ordered by position and carry verse_id to match original_v rows.
    """
    book = book.lower()
    is_nt = book in NT_BOOKS
    original_session = greek_session if is_nt else hebrew_session
    word_info_cls = GreekWordInfo if is_nt else WordInfo

    filters = [func.lower(Book.name).in_(book_name_variants(book)), Verse.chapter == chapter]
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
    """Combine the three query results into one dict per translation verse.

    Matching: original verse is found by verse NUMBER (original_by_verse), and word_info is
    grouped by the original verse's db id (word_info_by_verse_id). A translation verse with no
    original counterpart gets original=None and wordinfo=[].
    translation_v items only need `.verse`, so db rows and schema.Verse (ESV) both work.
    """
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
    """App-wide dependency (see FastAPI(...) in main.py): every endpoint needs a valid X-API-Key header, else 401."""
    if not secrets.compare_digest(x_api_key, API_KEY):
        raise fastapi.HTTPException(status_code=401, detail="Invalid API key")