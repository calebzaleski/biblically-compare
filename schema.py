from pydantic import BaseModel, ConfigDict
from typing import Optional


class WordInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    verse_id: int
    position: int
    hebrew: str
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


class Verse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    book_id: int
    chapter: int
    verse: int
    text: Optional[str] = None
    verified: Optional[bool] = None


class VerseResponse(BaseModel):
    kjv: Optional[Verse] = None
    hebrew: Optional[Verse] = None
    wordinfo: list[WordInfo] = []