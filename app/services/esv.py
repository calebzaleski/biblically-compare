import os
lazy import sys
import re
import fastapi
import requests

from .. import schema

# ESV web API client. Called from passages.load_passage when translation == "esv".
# Every public function returns list[schema.Verse] (chapter, verse, text; no db ids).
# Flow: get_chapter/get_verse/get_verses -> get_esv -> HTTP GET -> split on [n] markers.

from dotenv import load_dotenv
load_dotenv()                      # copies .env values into os.environ
API_KEY = os.environ["ESV_KEY"]    # original line, now works
API_URL = 'https://api.esv.org/v3/passage/text/'

def get_esv(book, chapter, verse=""):
    """Single entry point for the ESV API. Always returns list[schema.Verse].

    verse: "" for a whole chapter, "3" for one verse, "1-5" for a range -> q="Book 1:3".
    Steps: 1) build query params  2) GET (raise on HTTP error / empty passage)
           3) split "[1] text [2] text" on the [n] markers into one Verse per number.
    Only valid within one chapter: every Verse is labeled with `chapter`.
    """
    params = {
        'q': f"{book} {chapter}:{verse}" if verse != "" else f"{book} {chapter}",
        'include-headings': False,
        'include-footnotes': False,
        'include-verse-numbers': True,
        'include-short-copyright': False,
        'include-passage-references': False,
        'include-first-verse-numbers': True,
        'indent-paragraphs': 0,
    }
    headers = {'Authorization': 'Token %s' % API_KEY}

    response = requests.get(API_URL, params=params, headers=headers)
    response.raise_for_status()
    passages = response.json().get('passages')
    if not passages or not passages[0].strip():
        raise ValueError(f"ESV passage not found: {params['q']}")

    # re.split with a capture group keeps the numbers: ['', '1', 'text', '2', 'text'...]; [1:] drops the leading ''
    parts = re.split(r'\[(\d+)\]', passages[0])[1:]
    verses = [schema.Verse(chapter=int(chapter), verse=int(n), text=t.strip())
              for n, t in zip(parts[::2], parts[1::2])]
    if not verses:
        raise ValueError(f"ESV passage not found: {params['q']}")
    return verses


def get_verse(book, chapter, verse):
    """One verse (used by /verse)."""
    return get_esv(book, chapter, verse)


def get_verses(book, chapter, verse_s, verse_e):
    """Inclusive verse range in one chapter (used by /verses)."""
    return get_esv(book, chapter, f"{verse_s}-{verse_e}")


def get_chapter(book, chapter):
    """Whole chapter (used by /chapter)."""
    return get_esv(book, chapter)


SEARCH_URL = 'https://api.esv.org/v3/passage/search/'


def search(term, book=None):
    """Word search over the ESV (used by /search_text_*). Returns list[dict] with keys
    book, chapter, verse, text -- the same columns search.py's SQL search produces.

    Pages through the ESV search API 100 results at a time. Raises a 413 if the term has
    over 10,000 hits (checked after page 1, so a huge search costs only one request).

    The ESV API can't limit a search to one book, so `book` filters the rows afterward, with the
    same case-insensitive whole-name match as the SQL search. None or "" keeps every book.
    The 10,000 check runs before that filter, so it counts hits across the whole Bible.
    """
    headers = {'Authorization': 'Token %s' % API_KEY}
    rows = []
    page, total_pages = 1, 1
    while page <= total_pages:
        response = requests.get(SEARCH_URL, params={'q': term, 'page-size': 100, 'page': page}, headers=headers)
        response.raise_for_status()
        data = response.json()
        if data.get('total_results', 0) > 10000:
            raise fastapi.HTTPException(status_code=413, detail="response is over 10,000 result rows.")
        total_pages = data.get('total_pages', 0)
        for result in data.get('results', []):
            # "1 John 3:16" -> book "1 John", chapter 3, verse 16
            result_book, chapter_verse = result['reference'].rsplit(' ', 1)
            chapter, verse = chapter_verse.split(':')
            if result_book == 'Psalm':  # ESV says "Psalm 23:1"; we return "Psalms" (see passages.BOOK_NAME_FIXES)
                result_book = 'Psalms'
            rows.append({'book': result_book, 'chapter': int(chapter), 'verse': int(verse), 'text': result['content']})
        page += 1
    if book:
        rows = [row for row in rows if row['book'].lower() == book.lower()]
    return rows
