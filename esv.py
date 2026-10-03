import os
import sys
import re
import requests

import schema

# ESV web API client. Called from helper.load_passage when translation == "esv".
# Every public function returns list[schema.Verse] (chapter, verse, text; no db ids).
# Flow: get_chapter/get_verse/get_verses -> get_esv -> HTTP GET -> split on [n] markers.

API_KEY = os.environ["ESV_KEY"]
API_URL = 'https://api.esv.org/v3/passage/text/'

def get_esv(book, chapter, verse=""):
    """Single entry point for the ESV API. Always returns list[schema.Verse].

    verse: "" for a whole chapter, "3" for one verse, "1-5" for a range -> q="Book 1:3".
    Steps: 1) build query params  2) GET (raise on HTTP error / empty passage)
           3) split "[1] text [2] text" on the [n] markers into one Verse per number.
    Only valid within one chapter: every Verse is labelled with `chapter`.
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
