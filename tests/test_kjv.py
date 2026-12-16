"""KJV (local kjv.db) side of /verse, /verses, /chapter, the text searches, and /translations.

Passage tests call passages.load_passage directly (the same function the endpoints use) and check
the KJV text. Search tests call search.search_content_strict / _loose with the kjv engine.
Translation tests check the registry in services/translations.py and the TRANSLATION_NOT_SUPPORTED error.

Passage tests need kjv.db (plus hebrew.db/greek.db, which load_passage also reads); search tests
need all three. The Docker build doesn't ship the dbs (they're mounted at runtime), so those tests
are skipped there and run via /test instead. The translation tests need no db and always run.
"""
import os
import fastapi
import pytest
from app import database
from app.services import passages, search, translations

DATA_DIR = os.environ.get("DATA_DIR", ".")
needs_dbs = pytest.mark.skipif(
    not all(os.path.exists(os.path.join(DATA_DIR, db)) for db in ("kjv.db", "hebrew.db", "greek.db")),
    reason="kjv.db / hebrew.db / greek.db not found in DATA_DIR",
)


def load(book, chapter, verse_s=None, verse_e=None):
    """Shortcut for passages.load_passage with the app's real db sessions and KJV text."""
    with database.Hebrew() as hebrew, database.Greek() as greek:
        return passages.load_passage(hebrew, greek, "kjv", book, chapter, verse_s, verse_e)


# --- passages -------------------------------------------------------------

@needs_dbs
def test_kjv_verse():
    """Genesis 1:1: one verse, real db row (so id/book_id are set, unlike ESV)."""
    payload = load("genesis", 1, 1)
    assert len(payload) == 1
    assert payload[0]["translation"] == "kjv"
    text = payload[0]["text"]
    assert text.book_id == 1
    assert text.chapter == 1
    assert text.verse == 1
    assert text.text == "In the beginning God created the heaven and the earth."


@needs_dbs
def test_kjv_verses():
    """John 3:16-18: verse range comes back in order."""
    payload = load("john", 3, 16, 18)
    assert [(v["text"].chapter, v["text"].verse, v["text"].text) for v in payload] == [
        (3, 16, "For God so loved the world, that he gave his only begotten Son, that whosoever believeth in him should not perish, but have everlasting life."),
        (3, 17, "For God sent not his Son into the world to condemn the world; but that the world through him might be saved."),
        (3, 18, "He that believeth on him is not condemned: but he that believeth not is condemned already, because he hath not believed in the name of the only begotten Son of God."),
    ]


@needs_dbs
def test_kjv_chapter():
    """Psalm 117: whole chapter; "psalm" and "psalms" both work (kjv.db says Psalms)."""
    for book in ("psalm", "psalms"):
        payload = load(book, 117)
        assert [(v["text"].chapter, v["text"].verse, v["text"].text) for v in payload] == [
            (117, 1, "O praise the LORD, all ye nations: praise him, all ye people."),
            (117, 2, "For his merciful kindness is great toward us: and the truth of the LORD endureth for ever. Praise ye the LORD."),
        ]


@needs_dbs
def test_kjv_not_found():
    """A verse or book that doesn't exist gives [] (app/routers/passages.py turns that into text=None for /verse)."""
    assert load("genesis", 1, 999) == []
    assert load("notabook", 1) == []


# --- search ---------------------------------------------------------------

@needs_dbs
def test_kjv_search_strict():
    """KJV spells it "Melchizedek" only in the OT (Hebrews says "Melchisedec"), so 2 hits.

    Same word as the ESV search test, which finds 10 (ESV uses one spelling everywhere).
    """
    result = search.search_content_strict("Melchizedek", translations.TRANSLATIONS["kjv"]["engine"], "kjv")
    assert result.occurred == 2
    assert result.in_verses == 2
    assert [(r.book, r.chapter, r.verse, r.text) for r in result.results] == [
        ("Genesis", 14, 18, "And Melchizedek king of Salem brought forth bread and wine: and he was the priest of the most high God."),
        ("Psalms", 110, 4, "The LORD hath sworn, and will not repent, Thou art a priest for ever after the order of Melchizedek."),
    ]
    # Each hit carries the Hebrew word glosses for that verse.
    assert all(r.translation == "kjv" and r.word_info for r in result.results)


@needs_dbs
def test_kjv_search_strict_vs_loose():
    """"wept": strict is whole-word only; loose also matches inside words like "swept"."""
    engine = translations.TRANSLATIONS["kjv"]["engine"]
    strict = search.search_content_strict("wept", engine, "kjv")
    loose = search.search_content_loose("wept", engine, "kjv")
    assert (strict.occurred, strict.in_verses) == (71, 68)
    assert (loose.occurred, loose.in_verses) == (75, 72)
    loose_only = {r.text for r in loose.results} - {r.text for r in strict.results}
    assert "And when he cometh, he findeth it swept and garnished." in loose_only


# --- search: book filter --------------------------------------------------

def books_in(result):
    return {r.book for r in result.results}


@needs_dbs
@pytest.mark.parametrize("search_fn", [search.search_content_strict, search.search_content_loose], ids=["strict", "loose"])
def test_kjv_search_no_book_searches_every_book(search_fn):
    """Leaving book out, None and "" all mean "search every book"."""
    engine = translations.TRANSLATIONS["kjv"]["engine"]
    default = search_fn("hyssop", engine, "kjv")
    assert default.in_verses == 12
    assert books_in(default) == {"1 Kings", "Exodus", "Hebrews", "John", "Leviticus", "Numbers", "Psalms"}
    for book in (None, ""):
        result = search_fn("hyssop", engine, "kjv", book)
        assert [(r.book, r.chapter, r.verse) for r in result.results] == [(r.book, r.chapter, r.verse) for r in default.results]


@needs_dbs
@pytest.mark.parametrize("search_fn", [search.search_content_strict, search.search_content_loose], ids=["strict", "loose"])
@pytest.mark.parametrize("book", ["Exodus", "exodus", "EXODUS"])
def test_kjv_search_one_book(search_fn, book):
    """A book limits results to that book, in any letter case."""
    result = search_fn("hyssop", translations.TRANSLATIONS["kjv"]["engine"], "kjv", book)
    assert result.occurred == 1
    assert result.in_verses == 1
    assert [(r.book, r.chapter, r.verse) for r in result.results] == [("Exodus", 12, 22)]
    assert result.results[0].word_info  # still carries the Hebrew word glosses


@needs_dbs
@pytest.mark.parametrize("search_fn", [search.search_content_strict, search.search_content_loose], ids=["strict", "loose"])
def test_kjv_search_word_not_in_book_is_empty(search_fn):
    """A word that exists elsewhere but not in this book gives an empty result, not an error."""
    result = search_fn("hyssop", translations.TRANSLATIONS["kjv"]["engine"], "kjv", "Genesis")
    assert result.results == []
    assert result.occurred == 0
    assert result.in_verses == 0


@needs_dbs
@pytest.mark.parametrize("search_fn", [search.search_content_strict, search.search_content_loose], ids=["strict", "loose"])
def test_kjv_search_book_is_whole_name(search_fn):
    """"John" means the Gospel only: "propitiation" is in 1 John and Romans but not John."""
    engine = translations.TRANSLATIONS["kjv"]["engine"]
    assert search_fn("propitiation", engine, "kjv", "John").results == []
    assert books_in(search_fn("propitiation", engine, "kjv", "1 John")) == {"1 John"}


@needs_dbs
@pytest.mark.parametrize("search_fn", [search.search_content_strict, search.search_content_loose], ids=["strict", "loose"])
def test_kjv_search_lists_at_most_1000(search_fn):
    """Big searches list the first 1000 verses, in Bible order, but count every match."""
    result = search_fn("lord", translations.TRANSLATIONS["kjv"]["engine"], "kjv")
    assert search.MAX_RESULTS == 1000
    assert len(result.results) == 1000
    assert result.in_verses > 6000
    assert result.occurred >= result.in_verses
    assert (result.results[0].book, result.results[0].chapter) == ("Genesis", 2)


@needs_dbs
def test_kjv_search_loose_retry_keeps_book():
    """When loose search retries with the word ending trimmed, it stays inside the book."""
    engine = translations.TRANSLATIONS["kjv"]["engine"]
    result = search.search_content_loose("detests", engine, "kjv", "Ezekiel")
    assert result.matched == "detest"
    assert result.results
    assert books_in(result) == {"Ezekiel"}


# --- translations registry (no db needed) ---------------------------------

def test_kjv_listed():
    """/translations lists kjv."""
    assert {"code": "kjv", "label": "King James Version"} in translations.list_translations()


def test_kjv_code_case_insensitive():
    """"KJV" and "kjv" resolve to the same entry."""
    assert passages.resolve_translation("KJV") is passages.resolve_translation("kjv")


def test_unknown_translation():
    """An unknown code is a 400 with error_code TRANSLATION_NOT_SUPPORTED."""
    with pytest.raises(fastapi.HTTPException) as err:
        passages.resolve_translation("nope")
    assert err.value.status_code == 400
    assert err.value.detail == {"error_code": "TRANSLATION_NOT_SUPPORTED", "translation": "nope"}
