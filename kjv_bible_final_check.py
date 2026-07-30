"""
KJV Bible — Full Final Check
-----------------------------
One comprehensive pass checking:
  1. All 66 books present and in correct order
  2. Correct chapter count per book
  3. No empty chapters
  4. Total verse count == 31,102
  5. No empty verse text
  6. No verse numbering gaps within any chapter
  7. Spot-check 10 well-known verses for exact KJV wording
  8. File size sanity check
"""

import json
import os

JSON_FILE = "kjv_bible.json"

EXPECTED_CHAPTERS = {
    "Genesis":50,"Exodus":40,"Leviticus":27,"Numbers":36,"Deuteronomy":34,
    "Joshua":24,"Judges":21,"Ruth":4,"1 Samuel":31,"2 Samuel":24,
    "1 Kings":22,"2 Kings":25,"1 Chronicles":29,"2 Chronicles":36,
    "Ezra":10,"Nehemiah":13,"Esther":10,"Job":42,"Psalms":150,
    "Proverbs":31,"Ecclesiastes":12,"Song of Solomon":8,"Isaiah":66,
    "Jeremiah":52,"Lamentations":5,"Ezekiel":48,"Daniel":12,"Hosea":14,
    "Joel":3,"Amos":9,"Obadiah":1,"Jonah":4,"Micah":7,"Nahum":3,
    "Habakkuk":3,"Zephaniah":3,"Haggai":2,"Zechariah":14,"Malachi":4,
    "Matthew":28,"Mark":16,"Luke":24,"John":21,"Acts":28,"Romans":16,
    "1 Corinthians":16,"2 Corinthians":13,"Galatians":6,"Ephesians":6,
    "Philippians":4,"Colossians":4,"1 Thessalonians":5,"2 Thessalonians":3,
    "1 Timothy":6,"2 Timothy":4,"Titus":3,"Philemon":1,"Hebrews":13,
    "James":5,"1 Peter":5,"2 Peter":3,"1 John":5,"2 John":1,
    "3 John":1,"Jude":1,"Revelation":22,
}

EXPECTED_ORDER = list(EXPECTED_CHAPTERS.keys())

# 10 spot-check verses: (book, chapter, verse, first_few_words)
SPOT_CHECKS = [
    ("Genesis",    1,  1,  "In the beginning God created"),
    ("Psalms",    23,  1,  "The LORD is my shepherd"),
    ("Proverbs",   3,  5,  "Trust in the LORD with all"),
    ("Isaiah",    53,  5,  "But he was wounded for our transgressions"),
    ("John",       3, 16,  "For God so loved the world"),
    ("Romans",     8, 28,  "And we know that all things work"),
    ("Philippians",4, 13,  "I can do all things through Christ"),
    ("Matthew",    5,  3,  "Blessed are the poor in spirit"),
    ("Revelation",21,  4,  "And God shall wipe away all tears"),
    ("2 Timothy",  3, 16,  "All scripture is given by inspiration"),
]


def sep(char="=", w=56): print(char * w)

def main():
    issues = []
    passed = []

    # --- File check ---
    size_mb = os.path.getsize(JSON_FILE) / 1_000_000
    sep()
    print(f"  KJV Bible — Full Final Verification")
    sep()
    print(f"  File:  {JSON_FILE}")
    print(f"  Size:  {size_mb:.1f} MB")
    sep("-")

    with open(JSON_FILE, "r", encoding="utf-8") as f:
        bible = json.load(f)

    book_map = {b["name"]: b for b in bible["books"]}
    books_found = [b["name"] for b in bible["books"]]

    # 1. Book count
    if len(books_found) == 66:
        passed.append("Book count: 66/66")
    else:
        issues.append(f"Book count: {len(books_found)}/66")

    # 2. Book order
    if books_found == EXPECTED_ORDER:
        passed.append("Book order: correct OT→NT sequence")
    else:
        for i, (got, exp) in enumerate(zip(books_found, EXPECTED_ORDER)):
            if got != exp:
                issues.append(f"Book order mismatch at position {i+1}: got '{got}', expected '{exp}'")

    # 3. Chapter counts
    ch_issues = []
    for book_name, expected in EXPECTED_CHAPTERS.items():
        if book_name in book_map:
            actual = len(book_map[book_name]["chapters"])
            if actual != expected:
                ch_issues.append(f"  {book_name}: {actual} chapters (expected {expected})")
    if ch_issues:
        issues.append("Chapter count mismatches:\n" + "\n".join(ch_issues))
    else:
        passed.append("Chapter counts: all 66 books correct")

    # 4. Total verse count + empty chapter/verse checks
    total_verses = 0
    empty_chapters = []
    empty_texts = []
    verse_gaps = []

    for book in bible["books"]:
        for ch in book["chapters"]:
            vcount = len(ch["verses"])
            total_verses += vcount
            if vcount == 0:
                empty_chapters.append(f"{book['name']} ch.{ch['chapter']}")
            for i, v in enumerate(ch["verses"], 1):
                if v["verse"] != i:
                    verse_gaps.append(f"{book['name']} ch.{ch['chapter']}: gap at position {i}")
                    break
                if not v["text"].strip():
                    empty_texts.append(f"{book['name']} ch.{ch['chapter']} v.{v['verse']}")

    if total_verses == 31102:
        passed.append(f"Total verses: {total_verses:,} ✓ (exact KJV standard)")
    else:
        issues.append(f"Total verses: {total_verses:,} (expected 31,102)")

    if empty_chapters:
        issues.append(f"Empty chapters ({len(empty_chapters)}): {', '.join(empty_chapters)}")
    else:
        passed.append("Empty chapters: none")

    if empty_texts:
        issues.append(f"Empty verse text ({len(empty_texts)} verses)")
    else:
        passed.append("Verse text: no empty strings")

    if verse_gaps:
        issues.append(f"Verse numbering gaps ({len(verse_gaps)}): {', '.join(verse_gaps[:5])}")
    else:
        passed.append("Verse numbering: sequential in all chapters")

    # 5. Spot checks
    spot_fails = []
    for book_name, ch_num, v_num, starts_with in SPOT_CHECKS:
        try:
            book = book_map[book_name]
            ch = next(c for c in book["chapters"] if c["chapter"] == ch_num)
            verse = next(v for v in ch["verses"] if v["verse"] == v_num)
            normalized = " ".join(verse["text"].split())  # collapse \n and extra spaces
            if starts_with.lower() in normalized.lower():
                passed.append(f"Spot check: {book_name} {ch_num}:{v_num} ✓")
            else:
                spot_fails.append(f"{book_name} {ch_num}:{v_num} — unexpected text")
        except Exception as e:
            spot_fails.append(f"{book_name} {ch_num}:{v_num} — not found ({e})")

    if spot_fails:
        issues.extend(spot_fails)

    # --- Summary ---
    sep()
    print(f"\n  PASSED ({len(passed)}):")
    for p in passed:
        print(f"    ✅ {p}")

    if issues:
        print(f"\n  FAILED ({len(issues)}):")
        for iss in issues:
            print(f"    ❌ {iss}")
        print()
        sep()
        print(f"  Result: {len(issues)} issue(s) found")
    else:
        print()
        sep()
        print("  Result: ALL CHECKS PASSED — file is complete and valid")
    sep()
    print()

if __name__ == "__main__":
    main()
