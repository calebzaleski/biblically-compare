"""services/passages.py pieces not already covered by test_hebrew.py / test_greek.py / test_kjv.py.

- book_name_variants, build_verse_responses, require_api_key: plain functions, no db needed,
  so these always run (including the Docker build).
- load_passage with translation="esv": needs hebrew.db/greek.db (skipped when they aren't in
  DATA_DIR) and hits the live ESV API.
"""
import os
from types import SimpleNamespace
import fastapi
import pytest
from app import database, dependencies
from app.services import passages

DATA_DIR = os.environ.get("DATA_DIR", ".")
needs_dbs = pytest.mark.skipif(
    not all(os.path.exists(os.path.join(DATA_DIR, db)) for db in ("hebrew.db", "greek.db")),
    reason="hebrew.db / greek.db not found in DATA_DIR",
)


# --- book_name_variants ---------------------------------------------------

def test_book_name_variants_psalm():
    """Either spelling, any case, gives both spellings (hebrew.db says Psalm, kjv.db says Psalms)."""
    assert passages.book_name_variants("Psalm") == {"psalm", "psalms"}
    assert passages.book_name_variants("PSALMS") == {"psalm", "psalms"}


def test_book_name_variants_other_book():
    """Books with one spelling everywhere just come back lowercased."""
    assert passages.book_name_variants("Genesis") == {"genesis"}


# --- build_verse_responses ------------------------------------------------
# Fake rows: build_verse_responses only reads .verse / .id / .verse_id, so SimpleNamespace is enough.

def test_build_verse_responses_pairs_by_verse():
    """Each translation verse gets the original with the same verse number, and only that verse's words."""
    translation_v = [SimpleNamespace(verse=1), SimpleNamespace(verse=2)]
    original_v = [SimpleNamespace(id=10, verse=1), SimpleNamespace(id=20, verse=2)]
    word_info = [SimpleNamespace(verse_id=10), SimpleNamespace(verse_id=20), SimpleNamespace(verse_id=20)]

    result = passages.build_verse_responses(translation_v, original_v, word_info, "kjv")

    assert [(r["text"].verse, r["original"].id, len(r["wordinfo"]), r["translation"]) for r in result] == [
        (1, 10, 1, "kjv"),
        (2, 20, 2, "kjv"),
    ]


def test_build_verse_responses_missing_original():
    """A translation verse with no original counterpart gets original=None and wordinfo=[]."""
    result = passages.build_verse_responses([SimpleNamespace(verse=5)], [], [], "kjv")
    assert len(result) == 1
    assert result[0]["text"].verse == 5
    assert result[0]["original"] is None
    assert result[0]["wordinfo"] == []


def test_build_verse_responses_empty():
    """No translation verses -> [] (even if originals exist)."""
    assert passages.build_verse_responses([], [SimpleNamespace(id=10, verse=1)], [], "kjv") == []


# --- require_api_key ------------------------------------------------------

def test_require_api_key_valid():
    """The key from env (API_KEY) is accepted."""
    assert dependencies.require_api_key(dependencies.API_KEY) is None


def test_require_api_key_wrong():
    """Any other key is a 401."""
    with pytest.raises(fastapi.HTTPException) as err:
        dependencies.require_api_key("wrong-key")
    assert err.value.status_code == 401
    assert err.value.detail == "Invalid API key"


# --- load_passage with ESV ------------------------------------------------

@needs_dbs
def test_load_passage_esv_hebrew():
    """Genesis 1:1 in ESV: text from the ESV API, Hebrew original + 7 words from hebrew.db."""
    with database.Hebrew() as hebrew, database.Greek() as greek:
        payload = passages.load_passage(hebrew, greek, "esv", "genesis", 1, 1)
    assert len(payload) == 1
    assert payload[0]["translation"] == "esv"
    assert payload[0]["text"].text == "In the beginning, God created the heavens and the earth."
    assert payload[0]["text"].id is None  # API-backed: no db row
    assert payload[0]["original"].verse == 1
    assert len(payload[0]["wordinfo"]) == 7


@needs_dbs
def test_load_passage_esv_greek():
    """John 11:35 in ESV: text from the ESV API, Greek original + 3 words from greek.db."""
    with database.Hebrew() as hebrew, database.Greek() as greek:
        payload = passages.load_passage(hebrew, greek, "ESV", "john", 11, 35)  # code is case-insensitive
    assert len(payload) == 1
    assert payload[0]["translation"] == "esv"
    assert payload[0]["text"].text == "Jesus wept."
    assert payload[0]["original"].verse == 35
    assert len(payload[0]["wordinfo"]) == 3
