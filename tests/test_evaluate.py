"""services/search.py: /search_def, the 10,000-row limit, Psalm->Psalms bridging, and ESV text search.

(kjv strict/loose text search is covered in test_kjv.py.)

Everything here reads hebrew.db and greek.db (search attaches original-language glosses), and the
kjv tests also read kjv.db. The Docker build doesn't ship the dbs (they're mounted at runtime), so
these are skipped there and run via /test instead. The ESV test also hits the live ESV API.
"""
import os
import re
import fastapi
import pytest
from app.services import search, translations

DATA_DIR = os.environ.get("DATA_DIR", ".")
pytestmark = pytest.mark.skipif(
    not all(os.path.exists(os.path.join(DATA_DIR, db)) for db in ("kjv.db", "hebrew.db", "greek.db")),
    reason="kjv.db / hebrew.db / greek.db not found in DATA_DIR",
)

KJV = translations.TRANSLATIONS["kjv"]["engine"]


# --- search_def -----------------------------------------------------------

def test_search_def():
    """"hyssop": 16 words whose definition mentions hyssop, from both Hebrew (OT) and Greek (NT)."""
    result = search.search_def("hyssop")
    assert result.occurred == 16
    assert [(r.book, r.chapter, r.verse, r.transliteration) for r in result.results] == [
        ("Exodus", 12, 22, "a·gud·dat"),
        ("Exodus", 12, 22, "e·zo·wv"),
        ("Leviticus", 14, 4, "ve·e·zov"),
        ("Leviticus", 14, 6, "ha·e·zov"),
        ("Leviticus", 14, 49, "ve·e·zov"),
        ("Leviticus", 14, 51, "ha·e·zov"),
        ("Leviticus", 14, 52, "u·va·e·zov"),
        ("Numbers", 19, 6, "ve·e·zo·wv"),
        ("Numbers", 19, 18, "e·zo·wv"),
        ("2 Samuel", 2, 25, "la·a·gud·dah"),
        ("1 Kings", 4, 33, "ha·e·zo·wv"),
        ("Psalms", 51, 7, "ve·e·zo·wv"),  # hebrew.db says "Psalm"; search_def renames it
        ("Isaiah", 58, 6, "a·gud·do·wt"),
        ("Amos", 9, 6, "va·a·gud·da·to"),
        ("John", 19, 29, "hussōpō"),
        ("Hebrews", 9, 19, "hussōpou"),
    ]


def test_search_def_whole_word():
    """Every hit has the search term as a whole word in its definition (case-insensitive)."""
    result = search.search_def("hyssop")
    assert all(re.search(r"\bhyssop\b", r.definition, re.IGNORECASE) for r in result.results)


# --- 10,000-row limit -----------------------------------------------------

@pytest.mark.parametrize("search", [
    lambda: search.search_def("the"),
    lambda: search.search_content_strict("the", KJV, "kjv"),
    lambda: search.search_content_loose("the", KJV, "kjv"),
], ids=["search_def", "strict", "loose"])
def test_too_many_results(search):
    """A very common word ("the") is over 10,000 rows, so the search refuses with a 413."""
    with pytest.raises(fastapi.HTTPException, match="413.*over 10,000"):
        search()


# --- Psalm -> Psalms bridging ---------------------------------------------

def test_search_psalms_gets_hebrew():
    """kjv.db says "Psalms", hebrew.db says "Psalm"; the search still attaches Psalm 51:7's Hebrew glosses."""
    result = search.search_content_strict("hyssop", KJV, "kjv")
    psalm = [r for r in result.results if (r.book, r.chapter, r.verse) == ("Psalms", 51, 7)]
    assert len(psalm) == 1
    assert len(psalm[0].word_info) == 6


# --- ESV ------------------------------------------------------------------

def test_search_esv():
    """ESV search goes through the ESV API (no engine) and still gets Hebrew/Greek glosses attached."""
    result = search.search_content_strict("Melchizedek", None, "esv")
    assert result.occurred == 10
    assert result.in_verses == 10
    assert [(r.book, r.chapter, r.verse, len(r.word_info)) for r in result.results] == [
        ("Genesis", 14, 18, 11),
        ("Psalms", 110, 4, 11),
        ("Hebrews", 5, 6, 14),
        ("Hebrews", 5, 10, 9),
        ("Hebrews", 6, 20, 15),
        ("Hebrews", 7, 1, 23),
        ("Hebrews", 7, 10, 12),
        ("Hebrews", 7, 11, 32),
        ("Hebrews", 7, 15, 13),
        ("Hebrews", 7, 17, 12),
    ]
    assert all(r.translation == "esv" for r in result.results)
