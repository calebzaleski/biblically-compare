"""
Builds build/hebrew.db: a copy of today's hebrew.db, upgraded with
  - word_info.word_ref    "book.chapter.verse.word", numbers only, word from 1
  - word_info.language    hebrew / aramaic (from the OSHB morph code's first letter)
  - word_info.lexicon_id  "BDB:Hnnnn" -> lexicon.id
  - lexicon               one row per BDB entry: full text + structured definition_json
  - db_info               build date, sources, formats

Why a copy and not a from-scratch build: verses.text comes from a file that isn't in source/, and
every existing column must stay exactly as it is. Existing columns are never written.

Full definitions are matched by the "Hnnnn." the current definition starts with, not by the word's
Strong's number: 514 Strong's numbers point at a differently numbered BDB entry (e.g. H5921 -> H5922).

Run from the repo root:  .venv/bin/python -m source.Hebrew.build_hebrew_db
"""
import collections
import datetime
import hashlib
import json
import os
import re
import shutil
import sqlite3

from ..bdb_definition import bdb_plain_text, load_bdb, parse_bdb_definition
from ..lexicon_common import book_number_by_name, make_word_ref

SOURCE_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(os.path.dirname(SOURCE_DIR))
OLD_DB = os.path.join(REPO_DIR, "hebrew.db")
DB_PATH = os.path.join(REPO_DIR, "build", "hebrew.db")
BDB_FILE = os.path.join(SOURCE_DIR, "DictBDB.json")

ENTRY_RE = re.compile(r"^(H\d+[a-z]?)\.")
LANGUAGE_BY_PREFIX = {"H": "hebrew", "A": "aramaic"}


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    old_sha = _sha256(OLD_DB)
    shutil.copyfile(OLD_DB, DB_PATH)
    bdb = load_bdb(BDB_FILE)

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.executescript("""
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
        ALTER TABLE word_info ADD COLUMN word_ref VARCHAR(20);
        ALTER TABLE word_info ADD COLUMN language VARCHAR(10);
        ALTER TABLE word_info ADD COLUMN lexicon_id VARCHAR(20) REFERENCES lexicon (id);
    """)

    rows = cur.execute("""SELECT w.id, w.position, w.morph, w.definition, w.headword, w.verse_id,
                                 b.name, v.chapter, v.verse
                          FROM word_info w JOIN verses v ON v.id = w.verse_id JOIN books b ON b.id = v.book_id
                          ORDER BY w.id""").fetchall()

    # Words without a morph code take the majority language of their verse.
    verse_langs = collections.defaultdict(collections.Counter)
    for r in rows:
        lang = LANGUAGE_BY_PREFIX.get((r[2] or "")[:1])
        if lang:
            verse_langs[r[5]][lang] += 1

    updates, used, unmatched = [], {}, 0
    for wid, position, morph, definition, headword, verse_id, book, chapter, verse in rows:
        language = LANGUAGE_BY_PREFIX.get((morph or "")[:1])
        if not language:
            counts = verse_langs.get(verse_id)
            language = counts.most_common(1)[0][0] if counts else "hebrew"
        lexicon_id = None
        if definition:
            m = ENTRY_RE.match(definition)
            if m and m.group(1) in bdb:
                lexicon_id = f"BDB:{m.group(1)}"
                used.setdefault(m.group(1), headword)
            else:
                unmatched += 1
        word_ref = make_word_ref(book_number_by_name(book), chapter, verse, position + 1)
        updates.append((word_ref, language, lexicon_id, wid))

    for entry, headword in sorted(used.items()):
        raw = bdb[entry]
        cur.execute("INSERT INTO lexicon (id, source, entry, headword, definition, definition_json) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (f"BDB:{entry}", "BDB", entry, headword, bdb_plain_text(raw),
                     json.dumps(parse_bdb_definition(raw), ensure_ascii=False)))
    cur.executemany("UPDATE word_info SET word_ref = ?, language = ?, lexicon_id = ? WHERE id = ?", updates)
    cur.execute("CREATE UNIQUE INDEX ix_word_info_word_ref ON word_info (word_ref)")
    cur.execute("CREATE INDEX ix_word_info_lexicon_id ON word_info (lexicon_id)")

    info = {
        "built_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "builder": "source/Hebrew/build_hebrew_db.py",
        "sources": json.dumps([{"file": "hebrew.db (previous build)", "sha256": old_sha},
                               {"file": "source/Hebrew/DictBDB.json", "sha256": _sha256(BDB_FILE)}]),
        "lexicon": "BDB via DictBDB.json",
        "word_ref_format": "book.chapter.verse.word, numbers only, word from 1",
        "schema_version": "2",
    }
    cur.executemany("INSERT INTO db_info (key, value) VALUES (?, ?)", info.items())
    conn.commit()
    conn.execute("VACUUM")
    conn.close()

    aramaic = sum(1 for u in updates if u[1] == "aramaic")
    print(f"rows updated {len(updates)}, aramaic {aramaic}, lexicon rows {len(used)}, "
          f"unmatched definitions {unmatched}, size {os.path.getsize(DB_PATH) / 1e6:.1f} MB -> {DB_PATH}")


if __name__ == "__main__":
    main()
