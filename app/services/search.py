import re
import sys
import functools
import fastapi
import pandas as pd
from sqlalchemy import text

from .. import schema
from ..database import greek_engine, hebrew_engine
from . import esv, passages

pd.set_option('display.max_rows', None, 'display.max_columns', None, 'display.width', None)

# 877823dfa0638c1929d63cadcc8ec78458c25b22 esv api

# Searches list at most this many results. `occurred` and `in_verses` still count every match.
MAX_RESULTS = 1000

# # 'id', 'verse_id', 'position', 'hebrew', 'transliteration', 'gloss',
# # 'parsing', 'morph', 'segmented', 'strongs', 'headword', 'pos',
# # 'short_gloss', 'definition'

def search_def(search_term) -> schema.SearchResponse:
    query = text("""SELECT word_info.*, books.name AS book, verses.chapter AS chapter, verses.verse AS verse
                        FROM word_info
                                 JOIN verses ON word_info.verse_id = verses.id
                                 JOIN books ON verses.book_id = books.id
                        WHERE gloss LIKE :term OR short_gloss LIKE :term OR definition LIKE :term""")
    params = {"term": f"%{search_term}%"}
    df = pd.concat([
        pd.read_sql(query, con=hebrew_engine, params=params),
        pd.read_sql(query, con=greek_engine, params=params),
    ], ignore_index=True)
    # hebrew.db says "Psalm"; responses say "Psalms" -- see passages.BOOK_NAME_FIXES
    df['book'] = df['book'].replace(passages.BOOK_NAME_FIXES)
    filtered_df = df[df['definition'].str.contains(rf'\b{re.escape(search_term)}\b', case=False, na=False, regex=True)]
    if len(filtered_df) > 10000:
        raise fastapi.HTTPException(status_code=413, detail="response is over 10,000 result rows.")
    subset = filtered_df[['id', 'book', 'chapter', 'verse', 'short_gloss', 'gloss', 'transliteration', 'definition']].head(MAX_RESULTS)
    records = subset.astype(object).where(pd.notnull(subset), None).to_dict(orient='records')
    return schema.SearchResponse(
        results=[schema.SearchResult(**record) for record in records],
        occurred=len(filtered_df),
    )
def _translation_matches(search_term, engine, translation, book) -> pd.DataFrame:
    """Verses containing search_term as columns book, chapter, verse, text.
    esv -> ESV search API (engine is None); other -> LIKE query on the translation's db."""
    if translation == "esv":
        return pd.DataFrame(esv.search(search_term, book), columns=['book', 'chapter', 'verse', 'text'])
    return pd.read_sql(text("""SELECT books.name AS book, verses.chapter AS chapter, verses.verse AS verse,
                               verses.text AS text
                        FROM verses
                                 JOIN books ON verses.book_id = books.id
                        WHERE verses.text LIKE :text AND books.name LIKE :book"""),
                       con=engine, params={"text": f"%{search_term}%", "book": book if book else "%"})


def _intern(s):
    """Store each repeated gloss string once. Keeps None as None and "" as ""."""
    return None if s is None else sys.intern(s)


@functools.cache
def word_notes() -> dict:
    """(book, chapter, verse) -> [(short_gloss, gloss), ...] for every Hebrew and Greek word, in order.

    Loaded once and kept in memory. Text searches used to read all ~437,000 words from hebrew.db
    and greek.db on every request, which took about 9 seconds on the server. main.py loads this
    at startup so the first search doesn't pay for it. Words with neither gloss are left out.
    """
    query = text("""SELECT word_info.short_gloss, word_info.gloss, books.name AS book,
                           verses.chapter AS chapter, verses.verse AS verse
                    FROM word_info
                             JOIN verses ON word_info.verse_id = verses.id
                             JOIN books ON verses.book_id = books.id""")
    notes = {}
    for engine in (hebrew_engine, greek_engine):
        df = pd.read_sql(query, con=engine)
        # hebrew.db says "Psalm", translations say "Psalms" -- see passages.BOOK_NAME_FIXES
        df['book'] = df['book'].replace(passages.BOOK_NAME_FIXES)
        df = df.astype(object).where(pd.notnull(df), None)
        for short_gloss, gloss, book, chapter, verse in df.itertuples(index=False, name=None):
            if short_gloss is None and gloss is None:
                continue
            # The same glosses repeat thousands of times; interning stores each string once.
            notes.setdefault((book, int(chapter), int(verse)), []).append(
                (_intern(short_gloss), _intern(gloss)))
    return notes


def _content_response(translation_df, pattern, translation) -> schema.ContentSearchResponse:
    """Attach Hebrew/Greek glosses to each matched verse; `pattern` is the regex counted for `occurred`.
    Lists the first MAX_RESULTS verses; the counts cover all of them."""
    if len(translation_df) > 10000:
        raise fastapi.HTTPException(status_code=413, detail="response is over 10,000 result rows.")

    notes = word_notes()
    results = []
    # Verses with no Hebrew/Greek match (verse numbers differ, e.g. 2 Cor 13:14) get word_info [].
    for book, chapter, verse, text_ in translation_df[['book', 'chapter', 'verse', 'text']].head(MAX_RESULTS).itertuples(index=False, name=None):
        words = notes.get((book, int(chapter), int(verse)), [])
        results.append(schema.ContentSearchResult(
            book=book, chapter=chapter, verse=verse, text=text_, translation=translation,
            word_info=[{'short_gloss': short_gloss, 'gloss': gloss} for short_gloss, gloss in words],
        ))

    return schema.ContentSearchResponse(
        results=results,
        occurred=int(translation_df['text'].str.count(pattern, flags=re.IGNORECASE).sum()),
        in_verses=len(translation_df),
    )


_SUFFIXES = ('eth', 'est', 'ing', 'ed', 'es', 's')  # longest first


def _loose_stem(term: str) -> str:
    """Trim one common ending off the last word: detests -> detest, loveth -> lov.
    Keeps at least 3 letters so short words aren't cut down to almost nothing."""
    head, _, last = term.strip().rpartition(' ')
    for suf in _SUFFIXES:
        if last.lower().endswith(suf) and len(last) - len(suf) >= 3:
            last = last[:-len(suf)]
            break
    return f"{head} {last}".strip()


def search_content_loose(search_term, engine, translation, book=None) -> schema.ContentSearchResponse:
    # Search the word as typed first; only trim an ending when that finds nothing,
    # so "detest" stays "detest" but "detests" (not in the KJV) falls back to it.
    stem = search_term.strip()
    translation_df = _translation_matches(stem, engine, translation,book)
    if translation_df.empty and _loose_stem(stem) != stem:
        stem = _loose_stem(stem)
        translation_df = _translation_matches(stem, engine, translation,book)
    response = _content_response(translation_df, re.escape(stem), translation)
    response.matched = stem
    return response


def search_content_strict(search_term, engine, translation, book=None) -> schema.ContentSearchResponse:
    pattern = rf'\b{re.escape(search_term)}\b'
    translation_df = _translation_matches(search_term, engine, translation,book)
    translation_df = translation_df[translation_df['text'].str.contains(pattern, case=False, na=False, regex=True)]
    return _content_response(translation_df, pattern, translation)
