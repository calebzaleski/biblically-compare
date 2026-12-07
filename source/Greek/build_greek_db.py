"""
Builds greek.db from the STEPBible TAGNT (Translators Amalgamated Greek NT)
and TBESG (Translators Brief lexicon of Extended Strongs for Greek) files,
structured like hebrew.db: books / verses / word_info.

Only word-occurrences flagged as present in the Nestle-Aland / "Ancient"
reading (the 'N'/'n' flag) are kept, so the resulting text approximates
the modern critical text (MGNT/NA-equivalent) rather than TR or Byzantine.

Writes build/greek.db (never the live ./greek.db). Each Abbott-Smith entry is stored once in the
`lexicon` table (full text + structured definition_json); words point to it with lexicon_id.
Run from the repo root:  .venv/bin/python -m source.Greek.build_greek_db
"""
import datetime
import hashlib
import json
import os
import re
import sqlite3

from ..greek_definition import greek_plain_text, parse_greek_definition
from ..lexicon_common import BOOK_NUMBERS, make_word_ref

SOURCE_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(os.path.dirname(SOURCE_DIR))
DB_PATH = os.path.join(REPO_DIR, "build", "greek.db")

TAGNT_FILES = [
    "TAGNT Mat-Jhn - Translators Amalgamated Greek NT - STEPBible.org CC-BY.txt",
    "TAGNT Act-Rev - Translators Amalgamated Greek NT - STEPBible.org CC-BY.txt",
]
TBESG_FILE = "TBESG - Translators Brief lexicon of Extended Strongs for Greek - STEPBible.org CC BY.txt"

BOOK_NAMES = {
    "Mat": "Matthew", "Mrk": "Mark", "Luk": "Luke", "Jhn": "John", "Act": "Acts",
    "Rom": "Romans", "1Co": "1 Corinthians", "2Co": "2 Corinthians", "Gal": "Galatians",
    "Eph": "Ephesians", "Php": "Philippians", "Col": "Colossians",
    "1Th": "1 Thessalonians", "2Th": "2 Thessalonians", "1Ti": "1 Timothy",
    "2Ti": "2 Timothy", "Tit": "Titus", "Phm": "Philemon", "Heb": "Hebrews",
    "Jas": "James", "1Pe": "1 Peter", "2Pe": "2 Peter", "1Jn": "1 John",
    "2Jn": "2 John", "3Jn": "3 John", "Jud": "Jude", "Rev": "Revelation",
}
BOOK_ORDER = ["Mat", "Mrk", "Luk", "Jhn", "Act", "Rom", "1Co", "2Co", "Gal", "Eph",
              "Php", "Col", "1Th", "2Th", "1Ti", "2Ti", "Tit", "Phm", "Heb", "Jas",
              "1Pe", "2Pe", "1Jn", "2Jn", "3Jn", "Jud", "Rev"]

REF_RE = re.compile(r"^([A-Za-z0-9]+)\.(\d+)\.(\d+)#(\d+)=(.*)$")
GREEK_TRANSLIT_RE = re.compile(r"^(.*?)\s*\(([^)]*)\)\s*$")
TAG_RE = re.compile(r"<[^>]+>")
STRONG_SUFFIX_RE = re.compile(r"^([GH]\d+)[A-Za-z]*$")
# Typographic/editorial markers (paragraph pilcrows, stray artifacts) that
# aren't part of the Greek word itself and shouldn't be stored with it.
STRAY_MARKS_RE = re.compile(r"[¶¬]")

# Passages NA28 prints double-bracketed as "probably not original" and STEPBible
# therefore excludes from its "N" (Nestle-Aland) flag entirely, even though nearly
# every printed Bible still includes them. We include them but mark the verse
# unverified (verses.verified = 0) rather than silently omitting them.
DISPUTED_RANGES = [
    ("Mrk", (16, 9), (16, 20)),
    ("Jhn", (7, 53), (8, 11)),
]


def in_disputed_range(book_abbr, chapter, verse):
    for abbr, start, end in DISPUTED_RANGES:
        if abbr != book_abbr:
            continue
        if start <= (chapter, verse) <= end:
            return True
    return False


def load_lexicon():
    """eStrong -> (headword, transliteration, morph, gloss, definition, raw_html)"""
    lexicon = {}
    path = os.path.join(SOURCE_DIR, TBESG_FILE)
    with open(path, encoding="utf-8") as f:
        for line in f:
            cols = line.rstrip("\n").split("\t")
            if len(cols) < 8:
                continue
            estrong = cols[0].strip()
            if not re.match(r"^[GH]\d+$", estrong):
                continue
            headword, translit, morph, gloss, raw = cols[3], cols[4], cols[5], cols[6], cols[7]
            definition = greek_plain_text(raw)
            lexicon[estrong] = (headword.strip(), translit.strip(), morph.strip(), gloss.strip(), definition, raw)
    return lexicon


def lexicon_lookup(lexicon, strongs):
    """-> (matched key, entry) or None"""
    if strongs in lexicon:
        return strongs, lexicon[strongs]
    m = STRONG_SUFFIX_RE.match(strongs)
    if m and m.group(1) in lexicon:
        return m.group(1), lexicon[m.group(1)]
    return None


def parse_tagnt(lexicon):
    # (book_abbr, chapter, verse) -> list of
    #   (position, greek, translit, gloss, strongs, headword, short_gloss, morph, definition, lexicon_key)
    verses = {}
    disputed_verses = set()
    for filename in TAGNT_FILES:
        path = os.path.join(SOURCE_DIR, filename)
        with open(path, encoding="utf-8") as f:
            for line in f:
                cols = line.rstrip("\n").split("\t")
                if not cols or not cols[0]:
                    continue
                m = REF_RE.match(cols[0])
                if not m:
                    continue
                book_abbr, chapter, verse, position, flag = m.groups()
                if book_abbr not in BOOK_NAMES:
                    continue
                chapter, verse = int(chapter), int(verse)
                disputed = in_disputed_range(book_abbr, chapter, verse)
                if not disputed and "n" not in flag.lower():
                    continue  # not part of the Nestle-Aland / "Ancient" reading
                if len(cols) < 5:
                    continue

                greek_col, translation, strongs_grammar, headword_gloss = cols[1], cols[2], cols[3], cols[4]
                greek_col = STRAY_MARKS_RE.sub("", greek_col).strip()

                gm = GREEK_TRANSLIT_RE.match(greek_col.strip())
                if gm:
                    greek, translit = gm.group(1).strip(), gm.group(2).strip()
                else:
                    greek, translit = greek_col.strip(), None

                if "=" in strongs_grammar:
                    strongs, morph = strongs_grammar.split("=", 1)
                else:
                    strongs, morph = strongs_grammar, None

                if "=" in headword_gloss:
                    headword, short_gloss = headword_gloss.split("=", 1)
                else:
                    headword, short_gloss = headword_gloss, None

                found = lexicon_lookup(lexicon, strongs.strip())
                definition = found[1][4] if found else None
                lexicon_key = found[0] if found and definition else None

                key = (book_abbr, chapter, verse)
                verses.setdefault(key, []).append((
                    int(position), greek, translit, translation.strip(),
                    strongs.strip(), headword.strip(), short_gloss.strip() if short_gloss else None,
                    morph.strip() if morph else None, definition, lexicon_key,
                ))
                if disputed:
                    disputed_verses.add(key)
    return verses, disputed_verses


def build_db(verses, disputed_verses, lexicon):
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.executescript("""
        CREATE TABLE books (
            id INTEGER NOT NULL,
            name VARCHAR(30) NOT NULL,
            PRIMARY KEY (id),
            UNIQUE (name)
        );
        CREATE TABLE verses (
            id INTEGER NOT NULL,
            book_id INTEGER NOT NULL,
            chapter INTEGER NOT NULL,
            verse INTEGER NOT NULL,
            text TEXT,
            verified BOOLEAN,
            PRIMARY KEY (id),
            FOREIGN KEY(book_id) REFERENCES books (id)
        );
        CREATE TABLE word_info (
            id INTEGER NOT NULL,
            verse_id INTEGER NOT NULL,
            position INTEGER NOT NULL,
            greek VARCHAR(30) NOT NULL,
            transliteration VARCHAR(40),
            gloss VARCHAR(250),
            parsing VARCHAR(150),
            morph VARCHAR(30),
            segmented VARCHAR(30),
            strongs VARCHAR(6),
            headword VARCHAR(80),
            pos VARCHAR(120),
            short_gloss VARCHAR(150),
            definition TEXT,
            word_ref VARCHAR(20),
            language VARCHAR(10),
            lexicon_id VARCHAR(20),
            PRIMARY KEY (id),
            FOREIGN KEY(verse_id) REFERENCES verses (id),
            FOREIGN KEY(lexicon_id) REFERENCES lexicon (id)
        );
        CREATE TABLE lexicon (
            id VARCHAR(20) NOT NULL,
            source VARCHAR(10) NOT NULL,
            entry VARCHAR(10) NOT NULL,
            headword VARCHAR(80),
            definition TEXT,
            definition_json TEXT,
            PRIMARY KEY (id)
        );
        CREATE TABLE db_info (
            key TEXT NOT NULL,
            value TEXT,
            PRIMARY KEY (key)
        );
    """)

    book_ids = {}
    for i, abbr in enumerate(BOOK_ORDER, start=1):
        cur.execute("INSERT INTO books (id, name) VALUES (?, ?)", (i, BOOK_NAMES[abbr]))
        book_ids[abbr] = i

    verse_id = 1
    word_id = 1
    used_keys = set()
    for (book_abbr, chapter, verse_num), words in sorted(
            verses.items(), key=lambda kv: (BOOK_ORDER.index(kv[0][0]), kv[0][1], kv[0][2])):
        words.sort(key=lambda w: w[0])
        text = " ".join(w[1] for w in words)
        verified = 0 if (book_abbr, chapter, verse_num) in disputed_verses else 1
        cur.execute(
            "INSERT INTO verses (id, book_id, chapter, verse, text, verified) VALUES (?, ?, ?, ?, ?, ?)",
            (verse_id, book_ids[book_abbr], chapter, verse_num, text, verified),
        )
        for (position, greek, translit, gloss, strongs, headword, short_gloss, morph, definition,
             lexicon_key) in words:
            word_ref = make_word_ref(BOOK_NUMBERS[book_abbr], chapter, verse_num, position)
            lexicon_id = f"AS:{lexicon_key}" if lexicon_key else None
            cur.execute(
                """INSERT INTO word_info
                   (id, verse_id, position, greek, transliteration, gloss, parsing, morph,
                    segmented, strongs, headword, pos, short_gloss, definition,
                    word_ref, language, lexicon_id)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (word_id, verse_id, position, greek, translit, gloss, morph, morph,
                 None, strongs, headword, morph, short_gloss, definition,
                 word_ref, "greek", lexicon_id),
            )
            if lexicon_key:
                used_keys.add(lexicon_key)
            word_id += 1
        verse_id += 1

    for key in sorted(used_keys):
        headword, _, _, gloss, definition, raw = lexicon[key]
        cur.execute("INSERT INTO lexicon (id, source, entry, headword, definition, definition_json) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (f"AS:{key}", "AS", key, headword, definition,
                     json.dumps(parse_greek_definition(raw, gloss), ensure_ascii=False)))
    cur.execute("CREATE UNIQUE INDEX ix_word_info_word_ref ON word_info (word_ref)")
    cur.execute("CREATE INDEX ix_word_info_lexicon_id ON word_info (lexicon_id)")
    write_db_info(cur)

    conn.commit()
    conn.close()
    print(f"Wrote {verse_id - 1} verses and {word_id - 1} words to {DB_PATH}")
    print(f"lexicon rows: {len(used_keys)}")


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_db_info(cur):
    sources = [{"file": name, "sha256": _sha256(os.path.join(SOURCE_DIR, name))}
               for name in TAGNT_FILES + [TBESG_FILE]]
    info = {
        "built_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "builder": "source/Greek/build_greek_db.py",
        "sources": json.dumps(sources, ensure_ascii=False),
        "lexicon": "Abbott-Smith via STEPBible TBESG",
        "word_ref_format": "book.chapter.verse.word, numbers only, word from 1",
        "schema_version": "2",
    }
    cur.executemany("INSERT INTO db_info (key, value) VALUES (?, ?)", info.items())


if __name__ == "__main__":
    lexicon = load_lexicon()
    print(f"Loaded {len(lexicon)} lexicon entries")
    verses, disputed_verses = parse_tagnt(lexicon)
    print(f"Parsed {len(verses)} verses ({len(disputed_verses)} disputed, included but unverified)")
    build_db(verses, disputed_verses, lexicon)