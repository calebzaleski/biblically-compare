import os
import re
import pandas as pd
from sqlalchemy import create_engine, text
import schema
import esv
import helper

DATA_DIR = os.environ.get("DATA_DIR", ".")
hebrew_engine = create_engine(f"sqlite:///{os.path.join(DATA_DIR, 'hebrew.db')}")
greek_engine = create_engine(f"sqlite:///{os.path.join(DATA_DIR, 'greek.db')}")
pd.set_option('display.max_rows', None, 'display.max_columns', None, 'display.width', None)

# 877823dfa0638c1929d63cadcc8ec78458c25b22 esv api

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
    # hebrew.db says "Psalm"; responses say "Psalms" -- see helper.BOOK_NAME_FIXES
    df['book'] = df['book'].replace(helper.BOOK_NAME_FIXES)
    filtered_df = df[df['definition'].str.contains(rf'\b{re.escape(search_term)}\b', case=False, na=False, regex=True)]
    if len(filtered_df) > 10000:
        raise ValueError("response is over 10,000 result rows.")
    subset = filtered_df[['id', 'book', 'chapter', 'verse', 'short_gloss', 'gloss', 'transliteration', 'definition']]
    records = subset.astype(object).where(pd.notnull(subset), None).to_dict(orient='records')
    return schema.SearchResponse(
        results=[schema.SearchResult(**record) for record in records],
        occurred=len(filtered_df),
    )
def _translation_matches(search_term, engine, translation) -> pd.DataFrame:
    """Verses containing search_term as columns book, chapter, verse, text.
    esv -> ESV search API (engine is None); other -> LIKE query on the translation's db."""
    if translation == "esv":
        return pd.DataFrame(esv.search(search_term), columns=['book', 'chapter', 'verse', 'text'])
    return pd.read_sql(text("""SELECT books.name AS book, verses.chapter AS chapter, verses.verse AS verse,
                               verses.text AS text
                        FROM verses
                                 JOIN books ON verses.book_id = books.id
                        WHERE verses.text LIKE :term"""),
                       con=engine, params={"term": f"%{search_term}%"})


def _content_response(translation_df, pattern, translation) -> schema.ContentSearchResponse:
    """Attach Hebrew/Greek glosses to each matched verse; `pattern` is the regex counted for `occurred`."""
    if len(translation_df) > 10000:
        raise ValueError("response is over 10,000 result rows.")

    word_info_query = text("""SELECT word_info.short_gloss, word_info.gloss, books.name AS book,
                               verses.chapter AS chapter, verses.verse AS verse
                        FROM word_info
                                 JOIN verses ON word_info.verse_id = verses.id
                                 JOIN books ON verses.book_id = books.id""")
    df = pd.concat([
        pd.read_sql(word_info_query, con=hebrew_engine),
        pd.read_sql(word_info_query, con=greek_engine),
    ], ignore_index=True)
    # hebrew.db says "Psalm", translations say "Psalms" -- see helper.BOOK_NAME_FIXES
    df['book'] = df['book'].replace(helper.BOOK_NAME_FIXES)
    # left join: keep verses with no Hebrew/Greek match (verse numbers differ, e.g. 2 Cor 13:14)
    df = translation_df.merge(df, on=['book', 'chapter', 'verse'], how='left')
    df = df.astype(object).where(pd.notnull(df), None)

    results = []
    for (book, chapter, verse, text_), group in df.groupby(['book', 'chapter', 'verse', 'text'], sort=False):
        words = group[['short_gloss', 'gloss']]
        word_info = words.dropna(how='all').to_dict(orient='records')  # unmatched verse -> []
        results.append(schema.ContentSearchResult(
            book=book, chapter=chapter, verse=verse, text=text_, translation=translation, word_info=word_info,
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


def search_content_loose(search_term, engine, translation) -> schema.ContentSearchResponse:
    # Search the word as typed first; only trim an ending when that finds nothing,
    # so "detest" stays "detest" but "detests" (not in the KJV) falls back to it.
    stem = search_term.strip()
    translation_df = _translation_matches(stem, engine, translation)
    if translation_df.empty and _loose_stem(stem) != stem:
        stem = _loose_stem(stem)
        translation_df = _translation_matches(stem, engine, translation)
    response = _content_response(translation_df, re.escape(stem), translation)
    response.matched = stem
    return response


def search_content_strict(search_term, engine, translation) -> schema.ContentSearchResponse:
    pattern = rf'\b{re.escape(search_term)}\b'
    translation_df = _translation_matches(search_term, engine, translation)
    translation_df = translation_df[translation_df['text'].str.contains(pattern, case=False, na=False, regex=True)]
    return _content_response(translation_df, pattern, translation)
