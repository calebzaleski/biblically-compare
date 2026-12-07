from pydantic import BaseModel, ConfigDict
from typing import Optional


class WordInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    verse_id: int
    position: int
    original: str
    transliteration: Optional[str] = None
    gloss: Optional[str] = None
    parsing: Optional[str] = None
    morph: Optional[str] = None
    segmented: Optional[str] = None
    strongs: Optional[str] = None
    headword: Optional[str] = None
    pos: Optional[str] = None
    short_gloss: Optional[str] = None
    definition: Optional[str] = None
    word_ref: Optional[str] = None
    language: Optional[str] = None
    lexicon_id: Optional[str] = None


class Verse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: Optional[int] = None
    book_id: Optional[int] = None
    chapter: int
    verse: int
    text: Optional[str] = None
    verified: Optional[bool] = None


class VerseResponse(BaseModel):
    text: Optional[Verse] = None
    translation: Optional[str] = None
    original: Optional[Verse] = None
    wordinfo: list[WordInfo] = []


class SearchResult(BaseModel):
    id: int
    book: str
    chapter: int
    verse: int
    short_gloss: Optional[str] = None
    gloss: Optional[str] = None
    definition: Optional[str] = None
    transliteration: Optional[str] = None
    text: Optional[str] = None


class SearchResponse(BaseModel):
    results: list[SearchResult]
    occurred: int


class ContentWordInfo(BaseModel):
    short_gloss: Optional[str] = None
    gloss: Optional[str] = None


class ContentSearchResult(BaseModel):
    book: str
    chapter: int
    verse: int
    text: Optional[str] = None
    translation: Optional[str] = None
    word_info: list[ContentWordInfo] = []


class ContentSearchResponse(BaseModel):
    results: list[ContentSearchResult]
    occurred: int
    in_verses: int
    matched: str | None = None  # term actually searched (loose search trims endings)


class TranslationInfo(BaseModel):
    code: str
    label: str

class LexiconEntry(BaseModel):
    id: str
    source: str
    entry: str
    headword: Optional[str] = None
    definition: Optional[str] = None
    definition_json: Optional[dict] = None
