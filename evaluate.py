import os
import re
import pandas as pd
from sqlalchemy import create_engine, text
import schema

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
    filtered_df = df[df['definition'].str.contains(rf'\b{re.escape(search_term)}\b', case=False, na=False, regex=True)]
    if len(filtered_df) > 10000:
        raise ValueError("response is over 10,000 result rows.")
    subset = filtered_df[['id', 'book', 'chapter', 'verse', 'short_gloss', 'gloss', 'transliteration', 'definition']]
    records = subset.astype(object).where(pd.notnull(subset), None).to_dict(orient='records')
    return schema.SearchResponse(
        results=[schema.SearchResult(**record) for record in records],
        occurred=len(filtered_df),
    )
def search_content_loose(search_term, engine, translation) -> schema.ContentSearchResponse:
    translation_df = pd.read_sql(text("""SELECT books.name AS book, verses.chapter AS chapter, verses.verse AS verse,
                               verses.text AS text
                        FROM verses
                                 JOIN books ON verses.book_id = books.id
                        WHERE verses.text LIKE :term"""),
                          con=engine, params={"term": f"%{search_term}%"})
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
    df = translation_df.merge(df, on=['book', 'chapter', 'verse'], how='inner')
    df = df.astype(object).where(pd.notnull(df), None)

    results = []
    for (book, chapter, verse, text_), group in df.groupby(['book', 'chapter', 'verse', 'text'], sort=False):
        word_info = group[['short_gloss', 'gloss']].to_dict(orient='records')
        results.append(schema.ContentSearchResult(
            book=book, chapter=chapter, verse=verse, text=text_, translation=translation, word_info=word_info,
        ))

    return schema.ContentSearchResponse(
        results=results,
        occurred=int(translation_df['text'].str.count(re.escape(search_term), flags=re.IGNORECASE).sum()),
        in_verses=len(translation_df),
    )

def search_content_strict(search_term, engine, translation) -> schema.ContentSearchResponse:
    translation_df = pd.read_sql(text("""SELECT books.name AS book, verses.chapter AS chapter, verses.verse AS verse,
                               verses.text AS text
                        FROM verses
                                 JOIN books ON verses.book_id = books.id
                        WHERE verses.text LIKE :term"""),
                          con=engine, params={"term": f"%{search_term}%"})
    translation_df = translation_df[translation_df['text'].str.contains(rf'\b{re.escape(search_term)}\b', case=False, na=False, regex=True)]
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
    df = translation_df.merge(df, on=['book', 'chapter', 'verse'], how='inner')
    df = df.astype(object).where(pd.notnull(df), None)

    results = []
    for (book, chapter, verse, text_), group in df.groupby(['book', 'chapter', 'verse', 'text'], sort=False):
        word_info = group[['short_gloss', 'gloss']].to_dict(orient='records')
        results.append(schema.ContentSearchResult(
            book=book, chapter=chapter, verse=verse, text=text_, translation=translation, word_info=word_info,
        ))

    return schema.ContentSearchResponse(
        results=results,
        occurred=int(translation_df['text'].str.count(rf'\b{re.escape(search_term)}\b', flags=re.IGNORECASE).sum()),
        in_verses=len(translation_df),
    )



