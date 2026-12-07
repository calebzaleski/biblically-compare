"""Helpers shared by the greek.db / hebrew.db builders and the build checker.

Book numbers are canonical Protestant order: Genesis = 1 ... Malachi = 39, Matthew = 40 ...
Revelation = 66. Verse refs are stored as "book.chapter.verse" and word refs as
"book.chapter.verse.word", numbers only.
"""
import re

_CANON = [
    ("Gen", "Genesis"), ("Exo", "Exodus"), ("Lev", "Leviticus"), ("Num", "Numbers"),
    ("Deu", "Deuteronomy"), ("Jos", "Joshua"), ("Jdg", "Judges"), ("Rut", "Ruth"),
    ("1Sa", "1 Samuel"), ("2Sa", "2 Samuel"), ("1Ki", "1 Kings"), ("2Ki", "2 Kings"),
    ("1Ch", "1 Chronicles"), ("2Ch", "2 Chronicles"), ("Ezr", "Ezra"), ("Neh", "Nehemiah"),
    ("Est", "Esther"), ("Job", "Job"), ("Psa", "Psalms"), ("Pro", "Proverbs"),
    ("Ecc", "Ecclesiastes"), ("Sng", "Song of Solomon"), ("Isa", "Isaiah"), ("Jer", "Jeremiah"),
    ("Lam", "Lamentations"), ("Ezk", "Ezekiel"), ("Dan", "Daniel"), ("Hos", "Hosea"),
    ("Jol", "Joel"), ("Amo", "Amos"), ("Oba", "Obadiah"), ("Jon", "Jonah"), ("Mic", "Micah"),
    ("Nam", "Nahum"), ("Hab", "Habakkuk"), ("Zep", "Zephaniah"), ("Hag", "Haggai"),
    ("Zec", "Zechariah"), ("Mal", "Malachi"),
    ("Mat", "Matthew"), ("Mrk", "Mark"), ("Luk", "Luke"), ("Jhn", "John"), ("Act", "Acts"),
    ("Rom", "Romans"), ("1Co", "1 Corinthians"), ("2Co", "2 Corinthians"), ("Gal", "Galatians"),
    ("Eph", "Ephesians"), ("Php", "Philippians"), ("Col", "Colossians"),
    ("1Th", "1 Thessalonians"), ("2Th", "2 Thessalonians"), ("1Ti", "1 Timothy"),
    ("2Ti", "2 Timothy"), ("Tit", "Titus"), ("Phm", "Philemon"), ("Heb", "Hebrews"),
    ("Jas", "James"), ("1Pe", "1 Peter"), ("2Pe", "2 Peter"), ("1Jn", "1 John"),
    ("2Jn", "2 John"), ("3Jn", "3 John"), ("Jud", "Jude"), ("Rev", "Revelation"),
]

# Other spellings seen in the Abbott-Smith (TBESG) refs and the BDB links.
_VARIANTS = {
    "Matt": "Mat", "Mark": "Mrk", "Luke": "Luk", "John": "Jhn", "Acts": "Act", "1Cor": "1Co",
    "1Pet": "1Pe", "1Tim": "1Ti", "Phil": "Php", "Jude": "Jud", "Pss": "Psa", "PSS": "Psa",
    "1Jo": "1Jn", "2Jo": "2Jn", "3Jo": "3Jn", "Rth": "Rut", "Son": "Sng", "Eze": "Ezk",
    "Joe": "Jol", "Joh": "Jhn", "Jam": "Jas", "Mar": "Mrk", "Phi": "Php", "Nah": "Nam",
}

BOOK_NUMBERS = {abbr: i for i, (abbr, _) in enumerate(_CANON, start=1)}
BOOK_NUMBERS.update({v: BOOK_NUMBERS[k] for v, k in _VARIANTS.items()})

_NUMBER_BY_NAME = {name: i for i, (_, name) in enumerate(_CANON, start=1)}
_NUMBER_BY_NAME["Psalm"] = 19  # hebrew.db's name for Psalms


def book_number_by_name(name):
    return _NUMBER_BY_NAME[name]


def make_word_ref(book, chapter, verse, word):
    return f"{book}.{chapter}.{verse}.{word}"


_REF_HEAD_RE = re.compile(r"^\s*([1-3]?[A-Za-z]+)\.(\d+)\.(\d+(?:-\d+)?)\s*$")
_CV_RE = re.compile(r"^\s*(\d+)\.(\d+(?:-\d+)?)\s*$")
_V_RE = re.compile(r"^\s*(\d+(?:-\d+)?)\s*$")


def _ref(abbr, chapter, verse_text):
    first = verse_text.split("-")[0]
    num = BOOK_NUMBERS.get(abbr)
    return {"ref": f"{num}.{chapter}.{first}" if num else None,
            "display": f"{abbr} {chapter}:{verse_text}"}


def parse_ref_list(text):
    """Parse a STEPBible ref attribute like 'Act.14.4; 17.32' or 'Heb.7.21, 23'.

    ';' starts a new chapter.verse in the same book, ',' a new verse in the same chapter.
    Pieces that don't parse are skipped; an unparseable start returns [].
    """
    refs = []
    abbr = chapter = None
    for chunk in text.split(";"):
        for j, piece in enumerate(chunk.split(",")):
            m = _REF_HEAD_RE.match(piece)
            if m:
                abbr, chapter, verse = m.group(1), m.group(2), m.group(3)
                refs.append(_ref(abbr, chapter, verse))
                continue
            if abbr is None:
                return refs
            m = _CV_RE.match(piece) if j == 0 else None
            if m:
                chapter = m.group(1)
                refs.append(_ref(abbr, chapter, m.group(2)))
                continue
            m = _V_RE.match(piece)
            if m and j > 0:
                refs.append(_ref(abbr, chapter, m.group(1)))
    return refs


def ref_sort_key(r):
    if r["ref"] is None:
        return (1, 0, 0, 0)
    b, c, v = (int(x) for x in r["ref"].split("."))
    return (0, b, c, v)


_SPACE_BEFORE_PUNCT_RE = re.compile(r"\s+([,;:.)])")


def norm(text):
    """Collapse whitespace and drop spaces before , ; : . ) so differently spaced texts compare equal."""
    text = re.sub(r"\s+", " ", text or "").strip()
    return _SPACE_BEFORE_PUNCT_RE.sub(r"\1", text)


def sorted_unique_refs(refs):
    """Refs in Bible order with repeats (same ref and display) removed."""
    seen, out = set(), []
    for r in sorted(refs, key=ref_sort_key):
        k = (r["ref"], r["display"])
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out
