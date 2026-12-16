"""Greek (New Testament) side of /verse, /verses, /chapter.

These call passages.load_passage directly (the same function the endpoints use) and check that
NT books pull from greek.db (not hebrew.db) and the Greek original + word info get compiled
onto each KJV verse correctly.

Needs greek.db and kjv.db in DATA_DIR (default: repo root). The Docker build doesn't ship
the dbs (they're mounted at runtime), so this file is skipped there and runs via /test instead.
"""
import os
import unicodedata
import pytest
from app import database
from app.services import passages

DATA_DIR = os.environ.get("DATA_DIR", ".")
pytestmark = pytest.mark.skipif(
    not all(os.path.exists(os.path.join(DATA_DIR, db)) for db in ("greek.db", "kjv.db")),
    reason="greek.db / kjv.db not found in DATA_DIR",
)


def nfc(value):
    """Normalize Unicode so visually identical text compares equal.

    greek.db stores some accents/vowel marks in a non-standard Unicode form, and editors save
    the expected strings below in the standard (NFC) form, so both sides are normalized first.
    """
    if isinstance(value, str):
        return unicodedata.normalize("NFC", value)
    if isinstance(value, (list, tuple)):
        return type(value)(nfc(v) for v in value)
    return value


def load(book, chapter, verse_s=None, verse_e=None):
    """Shortcut for passages.load_passage with the app's real db sessions and KJV text."""
    with database.Hebrew() as hebrew, database.Greek() as greek:
        return passages.load_passage(hebrew, greek, "kjv", book, chapter, verse_s, verse_e)


def test_greek_verse():
    """John 11:35: one verse, Greek original attached, all 3 words in order."""
    payload = load("john", 11, 35)
    assert len(payload) == 1
    assert payload[0]["text"].text == "Jesus wept."
    original = payload[0]["original"]
    assert original.chapter == 11
    assert original.verse == 35
    assert nfc(original.text) == "ἐδάκρυσεν ὁ Ἰησοῦς."
    # (position, original, transliteration, gloss, strongs). Greek positions start at 1.
    assert nfc([(w.position, w.original, w.transliteration, w.gloss, w.strongs) for w in payload[0]["wordinfo"]]) == [
        (1, "ἐδάκρυσεν", "edakrusen", "Wept", "G1145"),
        (2, "ὁ", "ho", "<the>", "G3588"),
        (3, "Ἰησοῦς.", "Iēsous", "Jesus.", "G2424G"),
    ]


def test_greek_verses():
    """John 1:1-3: each KJV verse is paired with the Greek verse of the same number."""
    payload = load("john", 1, 1, 3)
    assert nfc([(v["text"].verse, v["original"].verse, v["original"].text) for v in payload]) == [
        (1, 1, "Ἐν ἀρχῇ ἦν ὁ λόγος, καὶ ὁ λόγος ἦν πρὸς τὸν θεόν, καὶ θεὸς ἦν ὁ λόγος."),
        (2, 2, "οὗτος ἦν ἐν ἀρχῇ πρὸς τὸν θεόν."),
        (3, 3, "πάντα δι᾽ αὐτοῦ ἐγένετο, καὶ χωρὶς αὐτοῦ ἐγένετο οὐδὲ ἓν ὃ γέγονεν."),
    ]
    # Words go with their own verse (not mixed between verses).
    for v in payload:
        assert {w.verse_id for w in v["wordinfo"]} == {v["original"].id}
    assert [len(v["wordinfo"]) for v in payload] == [17, 7, 12]
