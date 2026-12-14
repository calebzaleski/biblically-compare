"""Abbott-Smith (TBESG) definition parser for the greek.db rebuild.

source/ isn't in the Docker image, so this file skips itself there.
"""
import json
import os
import re
import sqlite3
import unicodedata
from functools import cache

import pytest

pytest.importorskip("source.lexicon_common")

from source.greek_definition import greek_plain_text, parse_greek_definition  # noqa: E402
from source.lexicon_common import ref_sort_key  # noqa: E402

TBESG = os.path.join("source", "Greek",
                     "TBESG - Translators Brief lexicon of Extended Strongs for Greek - STEPBible.org CC BY.txt")
pytestmark = pytest.mark.skipif(not os.path.exists(TBESG), reason="TBESG file not downloaded")


@cache
def _tbesg():
    rows = {}
    with open(TBESG, encoding="utf-8") as f:
        for line in f:
            cols = line.rstrip("\n").split("\t")
            if len(cols) >= 8 and re.match(r"^G\d+$", cols[0].strip()):
                rows[cols[0].strip()] = cols[7]
    return rows


def tbesg(key):
    return _tbesg()[key]


def current_greek_db_definition(strongs):
    if not os.path.exists("greek.db"):
        pytest.skip("greek.db not found")
    with sqlite3.connect("greek.db") as conn:
        return conn.execute("SELECT definition FROM word_info WHERE strongs = ? LIMIT 1", (strongs,)).fetchone()[0]


def test_agapao_structure():
    d = parse_greek_definition(tbesg("G0025"), "to love")
    assert d["headline"] == "to love"
    s1 = d["groups"][0]["senses"][0]
    assert s1["label"] == "1." and s1["text"].startswith("Of human affection")
    assert s1["refs"][0] == {"ref": "40.5.43", "display": "Mat 5:43"}
    assert s1["refs"] == sorted(s1["refs"], key=ref_sort_key)
    assert d["groups"][0]["senses"][1]["senses"][0]["label"] == "(a)"
    assert d["notes"].startswith("SYN.")


def test_article_groups():
    d = parse_greek_definition(tbesg("G3588"), "the/this/who")
    assert [g["label"] for g in d["groups"]][:2] == ["I.", "II."]
    assert d["groups"][0]["title"].startswith("As demonstr. pron.")
    assert "__" not in json.dumps(d, ensure_ascii=False)


def test_with_typo_becomes_c():
    d = parse_greek_definition(tbesg("G3588"), "the/this/who")
    labels = [x["label"] for g in d["groups"] for s in g["senses"] for x in s["senses"]]
    assert "(c)" in labels and "(with)" not in labels


def test_no_markers_entry():
    d = parse_greek_definition(tbesg("G0002"), "Aaron")
    assert len(d["groups"]) == 1 and d["groups"][0]["label"] is None
    assert unicodedata.normalize("NFC", "Ἀαρών") in unicodedata.normalize("NFC", d["intro"])
    assert "(al.)" in d["intro"] and "(," not in d["intro"]
    refs = [r for s in d["groups"][0]["senses"] for r in s["refs"]]
    assert refs and all(s["label"] is None for s in d["groups"][0]["senses"])


def test_nested_broken_ref_does_not_crash():
    html = "<b>x</b> __1. <b>y</b>: <ref='2Ti.4.8, 10'>II <ref='Tim.4.8'>Tim 4:8</ref>, 10</ref>, <ref='Sir.3.4'>Sir.3:4</ref>"
    refs = parse_greek_definition(html, None)["groups"][0]["senses"][0]["refs"]
    assert {"ref": "55.4.8", "display": "2Ti 4:8"} in refs
    assert refs[-1]["ref"] is None


def test_plain_text_matches_today():
    assert greek_plain_text(tbesg("G0025")) == current_greek_db_definition("G0025")


def test_link_inside_a_link_is_ignored():
    # TBESG G0025 has "<ref='2Ti.4.8, 10'>II <ref='Tim.4.8'>Tim 4:8</ref>..." -- the outer link is
    # right; the inner "Tim" has no 1/2 and showed as an unlinked "Tim 4:8".
    d = parse_greek_definition(tbesg("G0025"), "to love")
    refs = [r for g in d["groups"] for s in g["senses"] for r in s["refs"]]
    assert {"ref": "55.4.8", "display": "2Ti 4:8"} in refs
    assert {"ref": "55.4.10", "display": "2Ti 4:10"} in refs
    assert not [r for r in refs if r["display"].startswith("Tim")]
