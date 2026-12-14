"""End-to-end tests for every endpoint in app/routers/, through FastAPI's TestClient.

Each endpoint gets "happy path" tests plus error tests that send bad input on purpose and check
the status code and error body:
- 401 wrong API key, 422 missing API key or missing required param (FastAPI validation)
- 400 TRANSLATION_NOT_SUPPORTED for an unknown translation code
- 413 "over 10,000 result rows" when a search matches too much
- 404 unknown path, 405 wrong HTTP method (every endpoint is POST)

Not covered here: /test (it runs this suite, so it would call itself) and translation=esv
(needs the live ESV API; see test_helper.py / test_evaluate.py).

Db-backed tests skip themselves when kjv.db / hebrew.db / greek.db aren't in DATA_DIR
(e.g. during the Docker build). Auth, /translations, /quiz and routing tests always run.
"""
import os
import unicodedata

import pytest
from fastapi.testclient import TestClient
from app import dependencies
from app.services import quiz
from app.main import app

DATA_DIR = os.environ.get("DATA_DIR", ".")
needs_dbs = pytest.mark.skipif(
    not all(os.path.exists(os.path.join(DATA_DIR, db)) for db in ("kjv.db", "hebrew.db", "greek.db")),
    reason="kjv.db / hebrew.db / greek.db not found in DATA_DIR",
)

client = TestClient(app)
HEADERS = {"x-api-key": dependencies.API_KEY}
EMPTY_VERSE = {"text": None, "translation": "kjv", "original": None, "wordinfo": []}


def post(path, headers=HEADERS, **params):
    """POST with query params and the real API key (pass headers= to override)."""
    return client.post(path, params=params, headers=headers)


def assert_missing_param(r, name):
    """422 from FastAPI because a required query param wasn't sent."""
    assert r.status_code == 422
    assert r.json()["detail"][0]["type"] == "missing"
    assert r.json()["detail"][0]["loc"] == ["query", name]


def assert_unsupported_translation(r, code):
    assert r.status_code == 400
    assert r.json()["detail"] == {"error_code": "TRANSLATION_NOT_SUPPORTED", "translation": code}


def assert_too_many_rows(r):
    assert r.status_code == 413
    assert "10,000" in r.json()["detail"]


# --- auth (every endpoint) ------------------------------------------------

ALL_ENDPOINTS = ["/verse", "/verses", "/chapter", "/search_def", "/search_text_strict",
                 "/search_text_loose", "/translations", "/quiz", "/test"]


@pytest.mark.parametrize("path", ALL_ENDPOINTS)
def test_wrong_api_key_is_401(path):
    r = post(path, headers={"x-api-key": "wrong-key"})
    assert r.status_code == 401
    assert r.json() == {"detail": "Invalid API key"}


@pytest.mark.parametrize("path", ALL_ENDPOINTS)
def test_missing_api_key_is_422(path):
    r = post(path, headers={})
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"] == ["header", "x-api-key"]


# --- routing --------------------------------------------------------------

def test_unknown_path_is_404():
    assert post("/does_not_exist").status_code == 404


@pytest.mark.parametrize("path", ["/verse", "/chapter", "/translations", "/quiz"])
def test_get_instead_of_post_is_405(path):
    assert client.get(path, headers=HEADERS).status_code == 405


# --- /verse ---------------------------------------------------------------

@needs_dbs
def test_verse_genesis_1_1():
    r = post("/verse", book="genesis", chapter=1, verse=1)
    assert r.status_code == 200
    body = r.json()
    assert body["translation"] == "kjv"
    assert body["text"]["text"] == "In the beginning God created the heaven and the earth."
    assert (body["text"]["chapter"], body["text"]["verse"]) == (1, 1)
    assert body["original"] is not None  # Hebrew original paired in
    assert len(body["wordinfo"]) > 0


@needs_dbs
def test_verse_book_name_is_case_insensitive():
    r = post("/verse", book="GeNeSiS", chapter=1, verse=1)
    assert r.status_code == 200
    assert r.json()["text"]["verse"] == 1


@needs_dbs
def test_verse_new_testament_uses_greek():
    r = post("/verse", book="john", chapter=3, verse=16)
    assert r.status_code == 200
    body = r.json()
    assert "God so loved the world" in body["text"]["text"]
    assert body["original"] is not None


@needs_dbs
@pytest.mark.parametrize("params", [
    {"book": "genesis", "chapter": 1, "verse": 999},   # verse past end of chapter
    {"book": "genesis", "chapter": 999, "verse": 1},   # chapter past end of book
    {"book": "notabook", "chapter": 1, "verse": 1},    # unknown book
])
def test_verse_not_found_returns_empty(params):
    r = post("/verse", **params)
    assert r.status_code == 200
    assert r.json() == EMPTY_VERSE


@pytest.mark.parametrize("missing", ["book", "chapter", "verse"])
def test_verse_missing_param_is_422(missing):
    params = {"book": "genesis", "chapter": 1, "verse": 1}
    del params[missing]
    assert_missing_param(post("/verse", **params), missing)


def test_verse_unsupported_translation_is_400():
    assert_unsupported_translation(post("/verse", book="genesis", chapter=1, verse=1, translation="xyz"), "xyz")


@needs_dbs
def test_verse_non_number_chapter_is_422():
    assert post("/verse", book="genesis", chapter="abc", verse=1).status_code == 422


# --- /verses --------------------------------------------------------------

@needs_dbs
def test_verses_range_in_order():
    r = post("/verses", book="genesis", chapter=1, verse_s=1, verse_e=3)
    assert r.status_code == 200
    body = r.json()
    assert [v["text"]["verse"] for v in body] == [1, 2, 3]
    assert all(v["translation"] == "kjv" for v in body)


@needs_dbs
def test_verses_single_verse_range():
    r = post("/verses", book="genesis", chapter=1, verse_s=5, verse_e=5)
    assert r.status_code == 200
    assert [v["text"]["verse"] for v in r.json()] == [5]


@needs_dbs
@pytest.mark.parametrize("params", [
    {"book": "genesis", "chapter": 1, "verse_s": 5, "verse_e": 2},      # backwards range
    {"book": "genesis", "chapter": 999, "verse_s": 1, "verse_e": 3},    # no such chapter
    {"book": "notabook", "chapter": 1, "verse_s": 1, "verse_e": 3},     # unknown book
])
def test_verses_nothing_matches_returns_empty_list(params):
    r = post("/verses", **params)
    assert r.status_code == 200
    assert r.json() == []


@pytest.mark.parametrize("missing", ["book", "chapter", "verse_s", "verse_e"])
def test_verses_missing_param_is_422(missing):
    params = {"book": "genesis", "chapter": 1, "verse_s": 1, "verse_e": 3}
    del params[missing]
    assert_missing_param(post("/verses", **params), missing)


def test_verses_unsupported_translation_is_400():
    r = post("/verses", book="genesis", chapter=1, verse_s=1, verse_e=3, translation="xyz")
    assert_unsupported_translation(r, "xyz")


@needs_dbs
def test_verses_non_number_start_is_422():
    assert post("/verses", book="genesis", chapter=1, verse_s="a", verse_e=3).status_code == 422


# --- /chapter -------------------------------------------------------------

@needs_dbs
def test_chapter_genesis_1_has_31_verses():
    r = post("/chapter", book="genesis", chapter=1)
    assert r.status_code == 200
    assert [v["text"]["verse"] for v in r.json()] == list(range(1, 32))


@needs_dbs
@pytest.mark.parametrize("book", ["psalm", "psalms", "PSALM"])
def test_chapter_psalm_and_psalms_both_work(book):
    r = post("/chapter", book=book, chapter=23)
    assert r.status_code == 200
    body = r.json()
    assert len(body) == 6
    assert body[0]["text"]["text"] == "The LORD is my shepherd; I shall not want."
    assert body[0]["original"] is not None  # hebrew.db says "Psalm", still paired


@needs_dbs
@pytest.mark.parametrize("params", [
    {"book": "genesis", "chapter": 999},
    {"book": "notabook", "chapter": 1},
])
def test_chapter_not_found_returns_empty_list(params):
    r = post("/chapter", **params)
    assert r.status_code == 200
    assert r.json() == []


@pytest.mark.parametrize("missing", ["book", "chapter"])
def test_chapter_missing_param_is_422(missing):
    params = {"book": "genesis", "chapter": 1}
    del params[missing]
    assert_missing_param(post("/chapter", **params), missing)


def test_chapter_unsupported_translation_is_400():
    assert_unsupported_translation(post("/chapter", book="genesis", chapter=1, translation="xyz"), "xyz")


# --- /search_def ----------------------------------------------------------

@needs_dbs
def test_search_def_finds_results():
    r = post("/search_def", string="love")
    assert r.status_code == 200
    body = r.json()
    assert len(body["results"]) > 0
    assert body["occurred"] >= len(body["results"]) > 0
    first = body["results"][0]
    for key in ("book", "chapter", "verse", "definition"):
        assert key in first


@needs_dbs
def test_search_def_no_match_is_empty():
    r = post("/search_def", string="zzzzqqq")
    assert r.status_code == 200
    assert r.json() == {"results": [], "occurred": 0}


@needs_dbs
@pytest.mark.parametrize("string", ["", "a"])
def test_search_def_too_many_rows_is_400(string):
    assert_too_many_rows(post("/search_def", string=string))


def test_search_def_missing_string_is_422():
    assert_missing_param(post("/search_def"), "string")


# --- /search_text_strict and /search_text_loose ---------------------------

SEARCHES = ["/search_text_strict", "/search_text_loose"]


@needs_dbs
@pytest.mark.parametrize("path", SEARCHES)
def test_search_text_finds_love(path):
    r = post(path, string="love")
    assert r.status_code == 200
    body = r.json()
    assert body["occurred"] >= body["in_verses"] > 0
    assert len(body["results"]) > 0
    assert all(res["translation"] == "kjv" for res in body["results"])
    assert all("lov" in res["text"].lower() for res in body["results"])


@needs_dbs
@pytest.mark.parametrize("path", SEARCHES)
def test_search_text_results_count_matches_in_verses(path):
    body = post(path, string="love").json()
    assert len(body["results"]) == body["in_verses"]


@needs_dbs
def test_strict_is_whole_word_loose_is_substring():
    strict = post("/search_text_strict", string="love").json()
    loose = post("/search_text_loose", string="love").json()
    assert loose["in_verses"] > strict["in_verses"]  # loose also hits "lovest", "beloved", ...
    loose_texts = {(res["book"], res["chapter"], res["verse"]) for res in loose["results"]}
    strict_texts = {(res["book"], res["chapter"], res["verse"]) for res in strict["results"]}
    assert strict_texts <= loose_texts


@needs_dbs
@pytest.mark.parametrize("path", SEARCHES)
def test_search_text_no_match_is_empty(path):
    r = post(path, string="zzzzqqq")
    assert r.status_code == 200
    body = r.json()
    assert (body["results"], body["occurred"], body["in_verses"]) == ([], 0, 0)


@needs_dbs
@pytest.mark.parametrize("path,string", [("/search_text_strict", "the"), ("/search_text_loose", "e")])
def test_search_text_too_many_rows_is_400(path, string):
    assert_too_many_rows(post(path, string=string))


@pytest.mark.parametrize("path", SEARCHES)
def test_search_text_missing_string_is_422(path):
    assert_missing_param(post(path), "string")


@pytest.mark.parametrize("path", SEARCHES)
def test_search_text_unsupported_translation_is_400(path):
    assert_unsupported_translation(post(path, string="love", translation="xyz"), "xyz")


# --- /translations --------------------------------------------------------

def test_translations_lists_kjv():
    r = post("/translations")
    assert r.status_code == 200
    assert {"code": "kjv", "label": "King James Version"} in r.json()


# --- /quiz ----------------------------------------------------------------

def test_quiz_returns_a_real_book():
    r = post("/quiz")
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"book", "testament", "author"}
    assert body["testament"] in ("OT", "NT")
    assert body in quiz.BIBLE_BOOKS


# ---------- lexicon fields on words (schema v2 dbs) ----------

def _word(r, position):
    return next(w for w in r.json()["wordinfo"] if w["position"] == position)


@needs_dbs
def test_verse_words_have_lexicon_fields():
    r = post("/verse", book="John", chapter=3, verse=16, translation="kjv")
    assert r.status_code == 200
    w = _word(r, 3)
    assert (w["word_ref"], w["language"], w["lexicon_id"]) == ("43.3.16.3", "greek", "AS:G0025")
    r = post("/verse", book="Genesis", chapter=1, verse=1, translation="kjv")
    w = _word(r, 1)
    assert (w["word_ref"], w["language"], w["lexicon_id"]) == ("1.1.1.2", "hebrew", "BDB:H1254")


# ---------- /lexicon ----------

@needs_dbs
def test_lexicon_greek_entry():
    r = post("/lexicon", id="AS:G0025")
    assert r.status_code == 200
    body = r.json()
    assert body["id"] == "AS:G0025" and body["source"] == "AS" and body["entry"] == "G0025"
    nfc = lambda t: unicodedata.normalize("NFC", t)  # the lexicon uses ά (U+1F71), not ά (U+03AC)
    assert nfc(body["headword"]) == nfc("ἀγαπάω")
    assert body["definition_json"]["headline"] == "to love"
    assert nfc(body["definition"]).startswith(nfc("ἀγαπάω"))


@needs_dbs
def test_lexicon_hebrew_entry():
    r = post("/lexicon", id="BDB:H1254")
    assert r.status_code == 200
    assert r.json()["definition_json"]["headline"] == "shape, create"


@needs_dbs
@pytest.mark.parametrize("entry_id", ["BDB:H99999999", "as:G0025", "G0025", "XX:G0025"])
def test_lexicon_unknown_id_is_404(entry_id):
    r = post("/lexicon", id=entry_id)
    assert r.status_code == 404
    assert r.json() == {"detail": "LEXICON_ENTRY_NOT_FOUND"}


def test_lexicon_missing_id_is_422():
    assert_missing_param(post("/lexicon"), "id")


def test_lexicon_wrong_key_is_401():
    assert post("/lexicon", headers={"x-api-key": "wrong"}, id="AS:G0025").status_code == 401
