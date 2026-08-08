import pandas as pd
from sqlalchemy import create_engine, text
import schema
from schema import SearchResponse

engine = create_engine("sqlite:///hebrew.db")
pd.set_option('display.max_rows', None, 'display.max_columns', None, 'display.width', None)

# 877823dfa0638c1929d63cadcc8ec78458c25b22 esv api


# # 'id', 'verse_id', 'position', 'hebrew', 'transliteration', 'gloss',
# # 'parsing', 'morph', 'segmented', 'strongs', 'headword', 'pos',
# # 'short_gloss', 'definition'

# raw = main.get_verse('genesis', 6, 17)
# payload = schema.VerseResponse.model_validate(raw)
# print(f"KJV: {payload.kjv.text}")

def search_string(search_term) -> SearchResponse:
    df = pd.read_sql(text("""SELECT word_info.*, books.name AS book, verses.chapter AS chapter, verses.verse AS verse
                        FROM word_info
                                 JOIN verses ON word_info.verse_id = verses.id
                                 JOIN books ON verses.book_id = books.id
                        WHERE gloss LIKE :term OR short_gloss LIKE :term OR definition LIKE :term"""),
                      con=engine, params={"term": f"%{search_term}%"})
    filtered_df = df[df['definition'].str.contains(rf'\b{search_term}\b', case=False, na=False, regex=True)]
    if len(filtered_df) > 10000:
        raise ValueError("response is over 10,000 result rows.")
    subset = filtered_df[['id', 'book', 'chapter', 'verse', 'short_gloss', 'gloss', 'transliteration', 'definition']]
    records = subset.astype(object).where(pd.notnull(subset), None).to_dict(orient='records')
    return schema.SearchResponse(
        results=[schema.SearchResult(**record) for record in records],
        occurred=len(filtered_df),
    )



# output = search_string("ruach")
# print(output.results[104])

