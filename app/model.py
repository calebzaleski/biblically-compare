from sqlalchemy import Boolean, Column, ForeignKey, Integer, String, Text
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class Book(Base):
    __tablename__ = 'books'
    id = Column(Integer, primary_key=True)
    name = Column(String(30), nullable=False, unique=True)


class Verse(Base):
    __tablename__ = 'verses'
    id = Column(Integer, primary_key=True)
    book_id = Column(Integer, ForeignKey('books.id'), nullable=False)
    chapter = Column(Integer, nullable=False)
    verse = Column(Integer, nullable=False)
    text = Column(Text)
    verified = Column(Boolean)


class WordInfo(Base):
    __tablename__ = 'word_info'
    id = Column(Integer, primary_key=True)
    verse_id = Column(Integer, ForeignKey('verses.id'), nullable=False)
    position = Column(Integer, nullable=False)
    original = Column('hebrew', String(30), nullable=False)
    transliteration = Column(String(40))
    gloss = Column(String(250))
    parsing = Column(String(150))
    morph = Column(String(30))
    segmented = Column(String(30))
    strongs = Column(String(6))
    headword = Column(String(80))
    pos = Column(String(120))
    short_gloss = Column(String(150))
    definition = Column(Text)
    # schema v2 (see db_info): 'book.chapter.verse.word', hebrew/aramaic/greek, -> lexicon.id
    word_ref = Column(String(20))
    language = Column(String(10))
    lexicon_id = Column(String(20))


# greek.db's word_info table is identical in shape except for its word-text
# column ('greek' instead of 'hebrew'), so it needs its own metadata/Base to
# avoid colliding with WordInfo above. The `original` property lets it stand in
# for WordInfo wherever schema.WordInfo (which has an `original` field) is used.
GreekBase = declarative_base()


class GreekWordInfo(GreekBase):
    __tablename__ = 'word_info'
    id = Column(Integer, primary_key=True)
    verse_id = Column(Integer, ForeignKey('verses.id'), nullable=False)
    position = Column(Integer, nullable=False)
    greek = Column(String(30), nullable=False)
    transliteration = Column(String(40))
    gloss = Column(String(250))
    parsing = Column(String(150))
    morph = Column(String(30))
    segmented = Column(String(30))
    strongs = Column(String(6))
    headword = Column(String(80))
    pos = Column(String(120))
    short_gloss = Column(String(150))
    definition = Column(Text)
    # schema v2 (see db_info): 'book.chapter.verse.word', hebrew/aramaic/greek, -> lexicon.id
    word_ref = Column(String(20))
    language = Column(String(10))
    lexicon_id = Column(String(20))

    @property
    def original(self):
        return self.greek


# Both dbs (schema v2) hold a `lexicon` table of the same shape: each dictionary entry once, with
# its full text and a structured definition_json (a JSON string). Words point to it by lexicon_id.
LexiconBase = declarative_base()


class Lexicon(LexiconBase):
    __tablename__ = 'lexicon'
    id = Column(String(20), primary_key=True)   # 'AS:G0025' (greek.db) / 'BDB:H1254' (hebrew.db)
    source = Column(String(10), nullable=False)
    entry = Column(String(10), nullable=False)
    headword = Column(String(80))
    definition = Column(Text)
    definition_json = Column(Text)
