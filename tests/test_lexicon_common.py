"""Shared helpers for the lexicon rebuild (source/lexicon_common.py).

source/ isn't in the Docker image, so this file skips itself there.
"""
import pytest

pytest.importorskip("source.lexicon_common")

from source.lexicon_common import (  # noqa: E402
    BOOK_NUMBERS, book_number_by_name, make_word_ref, norm, parse_ref_list, ref_sort_key, sorted_unique_refs,
)


def test_book_numbers():
    assert BOOK_NUMBERS["Gen"] == 1 and BOOK_NUMBERS["Mal"] == 39
    assert BOOK_NUMBERS["Mat"] == 40 and BOOK_NUMBERS["Jhn"] == 43 and BOOK_NUMBERS["Rev"] == 66
    for abbr, n in [("Matt", 40), ("1Jo", 62), ("Pss", 19), ("PSS", 19), ("Rth", 8), ("Son", 22),
                    ("Eze", 26), ("Joh", 43), ("Jam", 59), ("Phi", 50), ("Mar", 41), ("Nah", 34)]:
        assert BOOK_NUMBERS[abbr] == n, abbr
    assert "Sir" not in BOOK_NUMBERS and "Tim" not in BOOK_NUMBERS and "3Ki" not in BOOK_NUMBERS


def test_book_number_by_name():
    assert book_number_by_name("Psalm") == 19 == book_number_by_name("Psalms")
    assert book_number_by_name("John") == 43 and book_number_by_name("1 Corinthians") == 46
    assert book_number_by_name("Song of Solomon") == 22 and book_number_by_name("Revelation") == 66
    with pytest.raises(KeyError):
        book_number_by_name("Sirach")


def test_make_word_ref():
    assert make_word_ref(43, 3, 16, 3) == "43.3.16.3"


def test_parse_ref_list():
    assert [r["ref"] for r in parse_ref_list("Act.14.4; 17.32")] == ["44.14.4", "44.17.32"]
    assert [r["ref"] for r in parse_ref_list("Heb.7.21, 23")] == ["58.7.21", "58.7.23"]
    assert parse_ref_list("Mat.5.43") == [{"ref": "40.5.43", "display": "Mat 5:43"}]
    assert parse_ref_list("Sir.3.4")[0]["ref"] is None
    assert parse_ref_list("garbage") == []


def test_parse_ref_range_keeps_first_verse():
    assert parse_ref_list("Gen.5.1-2") == [{"ref": "1.5.1", "display": "Gen 5:1-2"}]


def test_ref_sort_key():
    refs = [{"ref": None, "display": "Sir 3:4"}, {"ref": "44.17.28", "display": "Act 17:28"},
            {"ref": "40.5.43", "display": "Mat 5:43"}, {"ref": "40.22.37", "display": "Mat 22:37"}]
    assert [r["display"] for r in sorted(refs, key=ref_sort_key)] == \
        ["Mat 5:43", "Mat 22:37", "Act 17:28", "Sir 3:4"]


def test_norm():
    assert norm("a  , b ;c\n d") == "a, b;c d"


def test_sorted_unique_refs_drops_repeats():
    refs = [{"ref": "1.10.10", "display": "Gen 10:10"}, {"ref": "1.1.1", "display": "Gen 1:1"},
            {"ref": "1.10.10", "display": "Gen 10:10"}, {"ref": None, "display": "Sir 3:4"},
            {"ref": None, "display": "Sir 3:4"}]
    assert sorted_unique_refs(refs) == [{"ref": "1.1.1", "display": "Gen 1:1"},
                                        {"ref": "1.10.10", "display": "Gen 10:10"},
                                        {"ref": None, "display": "Sir 3:4"}]
