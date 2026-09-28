import os
import sys
import re
import requests
from types import SimpleNamespace

API_KEY = os.environ["ESV_KEY"]
API_URL = 'https://api.esv.org/v3/passage/text/'

# def get_verse:
#     verse =

def get_esv(book,chapter,verse,verse_numbers=False):
    passage = f"{book} {chapter} {verse}"
    params = {
        'q': passage,
        'include-headings': False,
        'include-footnotes': False,
        'include-verse-numbers': verse_numbers,
        'include-short-copyright': False,
        'include-passage-references': False,
        'include-first-verse-numbers': False,
        'indent-paragraphs': 0,

    }

    headers = {
        'Authorization': 'Token %s' % API_KEY
    }

    response = requests.get(API_URL, params=params, headers=headers)

    passage = response.json()['passages']

    return passage[0].strip() if passage else 'Error: Passage not found'

def get_verse(book,chapter,verse):
    verse = get_esv(book,chapter,verse)
    return verse.strip() if verse else 'Error: Verse not found'


def get_verses(book, chapter, verse_s, verse_e):
    verses = get_esv(book, chapter, f"{verse_s}-{verse_e}")
    return verses.strip() if verses else 'Error: Verse(s) not found'

def get_chapter(book, chapter):
    text = get_esv(book, chapter, "", verse_numbers=True)
    parts = re.split(r'\[(\d+)\]', text)[1:]
    return [SimpleNamespace(verse=int(n), chapter=int(chapter), text=t.strip())
            for n, t in zip(parts[::2], parts[1::2])]