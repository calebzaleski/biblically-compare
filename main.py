from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker
import logging
import evaluate
from model import Book, Verse, WordInfo
import fastapi
import schema

# fastapi dev main.py
logger = logging.getLogger("server")
logging.basicConfig(filename='main.log', level=logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
ch = logging.StreamHandler()
ch.setLevel(logging.INFO)
ch.setFormatter(formatter)
logger.addHandler(ch)


kjv = sessionmaker(bind=create_engine('sqlite:///kjv.db'))()
hebrew = sessionmaker(bind=create_engine('sqlite:///hebrew.db'))()

app = fastapi.FastAPI()

@app.post("/search", response_model=schema.SearchResponse)
def search(string):
    try:
        response = evaluate.search_string(string)
    except ValueError as e:
        logger.error(e)
        raise fastapi.HTTPException(status_code=400,detail=str(e))
    logger.info(f"/search: {string}")
    return response
@app.post("/verse", response_model=schema.VerseResponse)
def get_verse(book, chapter, verse):
    book = book.lower()
    kjv_verse = (kjv.query(Verse).join(Book).filter(func.lower(Book.name) == book, Verse.chapter == chapter, Verse.verse == verse).first())
    h_verse = (hebrew.query(Verse).join(Book).filter(func.lower(Book.name) == book, Verse.chapter == chapter, Verse.verse == verse).first())
    word_info = (hebrew.query(WordInfo).join(Verse, Verse.id == WordInfo.verse_id).join(Book, Book.id == Verse.book_id).filter(func.lower(Book.name) == book, Verse.chapter == chapter, Verse.verse == verse).filter(WordInfo.gloss.isnot(None)).filter(WordInfo.gloss != "-").order_by(WordInfo.position).all())
    return {'kjv': kjv_verse, 'hebrew': h_verse, 'wordinfo': word_info}

@app.post("/verses", response_model=list[schema.VerseResponse])
def get_verses(book, chapter, verse_s, verse_e):
    try:
        book = book.lower()
        kjv_v = (kjv.query(Verse).join(Book).filter(func.lower(Book.name) == book, Verse.chapter == chapter, Verse.verse.between(verse_s, verse_e)).order_by(Verse.verse).all())
        hebrew_v = (hebrew.query(Verse).join(Book).filter(func.lower(Book.name) == book, Verse.chapter == chapter, Verse.verse.between(verse_s, verse_e)).order_by(Verse.verse).all())
        word_info = (hebrew.query(WordInfo).join(Verse, Verse.id == WordInfo.verse_id).join(Book, Book.id == Verse.book_id).filter(func.lower(Book.name) == book, Verse.chapter == chapter, Verse.verse.between(verse_s, verse_e)).filter(WordInfo.gloss.isnot(None)).filter(WordInfo.gloss != "-").order_by(WordInfo.position).all())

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
    except Exception as e:
        logger.error(e)
        raise fastapi.HTTPException(status_code=400,detail=str(e))
@app.post("/chapter")
def get_chapter(book, chapter):
    print("hi")

@app.post("/chapters")
def get_chapters(book, chapter):
    print("hi")

# raw = get_verse('Ezra', 1, 2)
# payload = schema.VerseResponse.model_validate(raw)
# print(f"KJV: {payload.kjv.text}")
# print(f"Hebrew: {payload.hebrew.text}")
# for w in payload.wordinfo:
#     print(f"  {w.position}: {w.hebrew} ({w.transliteration}) - {w.gloss}")
