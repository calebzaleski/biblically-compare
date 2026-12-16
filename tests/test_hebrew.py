"""Hebrew (Old Testament) side of /verse, /verses, /chapter.

These call passages.load_passage directly (the same function the endpoints use) and check that
the Hebrew original verse + its word info get compiled onto each KJV verse correctly.

Needs hebrew.db and kjv.db in DATA_DIR (default: repo root). The Docker build doesn't ship
the dbs (they're mounted at runtime), so this file is skipped there and runs via /test instead.
"""
import os
import unicodedata
import pytest
from app import database
from app.services import passages

DATA_DIR = os.environ.get("DATA_DIR", ".")
pytestmark = pytest.mark.skipif(
    not all(os.path.exists(os.path.join(DATA_DIR, db)) for db in ("hebrew.db", "kjv.db")),
    reason="hebrew.db / kjv.db not found in DATA_DIR",
)


def nfc(value):
    """Normalize Unicode so visually identical text compares equal.

    hebrew.db stores some accents/vowel marks in a non-standard Unicode form, and editors save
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


def test_hebrew_verse():
    """Genesis 1:1: one verse, Hebrew original attached, all 7 words in order."""
    payload = load("genesis", 1, 1)
    assert len(payload) == 1
    original = payload[0]["original"]
    assert original.chapter == 1
    assert original.verse == 1
    assert nfc(original.text) == "בראשית ברא אלהים את השמים ואת הארץ"
    # (position, original, transliteration, gloss, strongs). Hebrew positions start at 0.
    assert nfc([(w.position, w.original, w.transliteration, w.gloss, w.strongs) for w in payload[0]["wordinfo"]]) == [
        (0, "בְּרֵאשִׁ֖ית", "be·re·sheet", "In the beginning", "H7225"),
        (1, "בָּרָ֣א", "ba·ra", "created", "H1254"),
        (2, "אֱלֹהִ֑ים", "e·lo·heem", "God", "H430"),
        (3, "אֵ֥ת", "et", "-", "H853"),
        (4, "הַשָּׁמַ֖יִם", "hash·sha·ma·yim", "the heavens", "H8064"),
        (5, "וְאֵ֥ת", "ve·et", "and", "H853"),
        (6, "הָאָֽרֶץ", "ha·a·rets", "the earth", "H776"),
    ]


def test_hebrew_verses():
    """Genesis 1:1-3: each KJV verse is paired with the Hebrew verse of the same number."""
    payload = load("genesis", 1, 1, 3)
    assert nfc([(v["text"].verse, v["original"].verse, v["original"].text) for v in payload]) == [
        (1, 1, "בראשית ברא אלהים את השמים ואת הארץ"),
        (2, 2, "והארץ היתה תהו ובהו וחשך על פני תהום ורוח אלהים מרחפת על פני המים"),
        (3, 3, "ויאמר אלהים יהי אור ויהי אור"),
    ]
    # Words go with their own verse (not mixed between verses).
    for v in payload:
        assert {w.verse_id for w in v["wordinfo"]} == {v["original"].id}
    assert [len(v["wordinfo"]) for v in payload] == [7, 14, 6]


def test_hebrew_chapter_psalm_spelling():
    """Psalm 117: "psalm" and "psalms" both work (hebrew.db says Psalm, kjv.db says Psalms).

    Note: hebrew.db has no verse text for this chapter (original.text is NULL), but word info is there.
    """
    for book in ("psalm", "psalms"):
        payload = load(book, 117)
        assert [(v["text"].verse, v["original"].verse, len(v["wordinfo"])) for v in payload] == [
            (1, 1, 8),
            (2, 2, 9),
        ]
