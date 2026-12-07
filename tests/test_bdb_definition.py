"""BDB (DictBDB.json) definition parser for the hebrew.db rebuild.

source/ isn't in the Docker image, so this file skips itself there.
"""
import os
import sqlite3

import pytest

pytest.importorskip("source.lexicon_common")

from source.bdb_definition import bdb_plain_text, load_bdb, parse_bdb_definition  # noqa: E402
from source.lexicon_common import norm, ref_sort_key  # noqa: E402


@pytest.fixture(scope="module")
def bdb():
    return load_bdb(os.path.join("source", "Hebrew", "DictBDB.json"))


def current_hebrew_db_definition(entry):
    if not os.path.exists("hebrew.db"):
        pytest.skip("hebrew.db not found")
    with sqlite3.connect("hebrew.db") as conn:
        return conn.execute("SELECT definition FROM word_info WHERE definition LIKE ? LIMIT 1",
                            (f"{entry}.%",)).fetchone()[0]


def _all_senses(d):
    stack = [s for g in d["groups"] for s in g["senses"]]
    while stack:
        s = stack.pop()
        stack.extend(s["senses"])
        yield s


def test_load_skips_dictinfo(bdb):
    assert "DictInfo" not in bdb and "H1254" in bdb


def test_bara(bdb):
    d = parse_bdb_definition(bdb["H1254"])
    assert d["headline"] == "shape, create"
    assert any(g["title"] == "Qal" for g in d["groups"])
    first = next(s for g in d["groups"] for s in g["senses"] if (s["label"] or "").startswith("1"))
    assert {"ref": "1.1.1", "display": "Gen 1:1"} in first["refs"]
    assert d["notes"] is None


def test_elohim_letters_nest(bdb):
    d = parse_bdb_definition(bdb["H430"])
    s1 = next(s for s in d["groups"][0]["senses"] if s["label"])  # an unlabeled intro-refs bullet may come first
    assert s1["label"] == "1." and [x["label"] for x in s1["senses"]][:2] == ["a.", "b."]
    assert d["headline"] is None


def test_continuation_link_gets_full_display(bdb):
    refs = [r for s in _all_senses(parse_bdb_definition(bdb["H1254"])) for r in s["refs"]]
    assert {"ref": "1.1.19", "display": "Gen 1:19"} in refs


def test_refs_sorted(bdb):
    for s in _all_senses(parse_bdb_definition(bdb["H430"])):
        assert s["refs"] == sorted(s["refs"], key=ref_sort_key)


def test_no_html_left(bdb):
    d = parse_bdb_definition(bdb["H853"])
    text = d["intro"] + " ".join(s["text"] for s in _all_senses(d))
    assert "<" not in text and "&#" not in text and "‎" not in text


@pytest.mark.parametrize("entry", ["H1254", "H430", "H853"])
def test_plain_text_lines_up_with_today(bdb, entry):
    assert norm(bdb_plain_text(bdb[entry])).startswith(norm(current_hebrew_db_definition(entry)))


def test_refs_unique_within_a_sense(bdb):
    for s in _all_senses(parse_bdb_definition(bdb["H7225"])):
        assert len(s["refs"]) == len({(r["ref"], r["display"]) for r in s["refs"]})
