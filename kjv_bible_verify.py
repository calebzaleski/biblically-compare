"""
KJV Bible Verifier
------------------
Checks kjv_bible.json for:
- All 66 books present
- Correct chapter counts per book
- No empty verse lists in any chapter
- Reports any issues found
"""

import json

# Expected chapter counts for all 66 books
EXPECTED = {
    "Genesis": 50, "Exodus": 40, "Leviticus": 27, "Numbers": 36,
    "Deuteronomy": 34, "Joshua": 24, "Judges": 21, "Ruth": 4,
    "1 Samuel": 31, "2 Samuel": 24, "1 Kings": 22, "2 Kings": 25,
    "1 Chronicles": 29, "2 Chronicles": 36, "Ezra": 10, "Nehemiah": 13,
    "Esther": 10, "Job": 42, "Psalms": 150, "Proverbs": 31,
    "Ecclesiastes": 12, "Song of Solomon": 8, "Isaiah": 66, "Jeremiah": 52,
    "Lamentations": 5, "Ezekiel": 48, "Daniel": 12, "Hosea": 14,
    "Joel": 3, "Amos": 9, "Obadiah": 1, "Jonah": 4, "Micah": 7,
    "Nahum": 3, "Habakkuk": 3, "Zephaniah": 3, "Haggai": 2,
    "Zechariah": 14, "Malachi": 4,
    "Matthew": 28, "Mark": 16, "Luke": 24, "John": 21, "Acts": 28,
    "Romans": 16, "1 Corinthians": 16, "2 Corinthians": 13, "Galatians": 6,
    "Ephesians": 6, "Philippians": 4, "Colossians": 4,
    "1 Thessalonians": 5, "2 Thessalonians": 3, "1 Timothy": 6,
    "2 Timothy": 4, "Titus": 3, "Philemon": 1, "Hebrews": 13,
    "James": 5, "1 Peter": 5, "2 Peter": 3, "1 John": 5,
    "2 John": 1, "3 John": 1, "Jude": 1, "Revelation": 22,
}

JSON_FILE = "kjv_bible.json"

def main():
    with open(JSON_FILE, "r", encoding="utf-8") as f:
        bible = json.load(f)

    issues = []
    book_names_found = [b["name"] for b in bible["books"]]

    # 1. Check all 66 books are present
    for expected_book in EXPECTED:
        if expected_book not in book_names_found:
            issues.append(f"MISSING BOOK: {expected_book}")

    # 2. Check each book
    total_chapters = 0
    total_verses = 0

    for book in bible["books"]:
        name = book["name"]
        chapters = book["chapters"]
        expected_ch = EXPECTED.get(name, "?")

        # Check chapter count
        if len(chapters) != expected_ch:
            issues.append(f"{name}: expected {expected_ch} chapters, got {len(chapters)}")

        # Check each chapter has verses
        for ch in chapters:
            ch_num = ch["chapter"]
            verses = ch["verses"]
            total_chapters += 1
            total_verses += len(verses)

            if len(verses) == 0:
                issues.append(f"{name} ch.{ch_num}: EMPTY (0 verses)")

            # Check verse numbers are sequential starting from 1
            for i, v in enumerate(verses, 1):
                if v["verse"] != i:
                    issues.append(f"{name} ch.{ch_num}: verse numbering gap at position {i} (got verse {v['verse']})")
                    break  # only report first gap per chapter

    # Report
    print(f"\n{'='*50}")
    print(f"  KJV Bible Verification Report")
    print(f"{'='*50}")
    print(f"  Books found:    {len(bible['books'])}/66")
    print(f"  Total chapters: {total_chapters}/1189")
    print(f"  Total verses:   {total_verses:,}")
    print(f"{'='*50}")

    if issues:
        print(f"\n❌ {len(issues)} ISSUE(S) FOUND:\n")
        for issue in issues:
            print(f"  - {issue}")
    else:
        print("\n✅ Everything checks out — no issues found!")

    print()

if __name__ == "__main__":
    main()
