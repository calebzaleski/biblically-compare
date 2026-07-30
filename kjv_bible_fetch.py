"""
KJV Bible Fetcher
-----------------
Fetches the full King James Version Bible from bible-api.com (free, no API key needed)
and saves it as a structured JSON file: kjv_bible.json

Output format:
{
  "translation": "KJV",
  "books": [
    {
      "name": "Genesis",
      "testament": "Old Testament",
      "chapters": [
        {
          "chapter": 1,
          "verses": [
            { "verse": 1, "text": "In the beginning..." }
          ]
        }
      ]
    }
  ]
}

Usage:
    pip install requests
    python3 kjv_bible_fetch.py
"""

import json
import time
import requests

# All 66 books with chapter counts and testament
# Multi-word book names use + for URL encoding (e.g. "1+Samuel")
BOOKS = [
    # --- Old Testament ---
    ("Genesis", 50, "Old Testament"),
    ("Exodus", 40, "Old Testament"),
    ("Leviticus", 27, "Old Testament"),
    ("Numbers", 36, "Old Testament"),
    ("Deuteronomy", 34, "Old Testament"),
    ("Joshua", 24, "Old Testament"),
    ("Judges", 21, "Old Testament"),
    ("Ruth", 4, "Old Testament"),
    ("1+Samuel", 31, "Old Testament"),
    ("2+Samuel", 24, "Old Testament"),
    ("1+Kings", 22, "Old Testament"),
    ("2+Kings", 25, "Old Testament"),
    ("1+Chronicles", 29, "Old Testament"),
    ("2+Chronicles", 36, "Old Testament"),
    ("Ezra", 10, "Old Testament"),
    ("Nehemiah", 13, "Old Testament"),
    ("Esther", 10, "Old Testament"),
    ("Job", 42, "Old Testament"),
    ("Psalms", 150, "Old Testament"),
    ("Proverbs", 31, "Old Testament"),
    ("Ecclesiastes", 12, "Old Testament"),
    ("Song+of+Solomon", 8, "Old Testament"),
    ("Isaiah", 66, "Old Testament"),
    ("Jeremiah", 52, "Old Testament"),
    ("Lamentations", 5, "Old Testament"),
    ("Ezekiel", 48, "Old Testament"),
    ("Daniel", 12, "Old Testament"),
    ("Hosea", 14, "Old Testament"),
    ("Joel", 3, "Old Testament"),
    ("Amos", 9, "Old Testament"),
    ("Obadiah", 1, "Old Testament"),
    ("Jonah", 4, "Old Testament"),
    ("Micah", 7, "Old Testament"),
    ("Nahum", 3, "Old Testament"),
    ("Habakkuk", 3, "Old Testament"),
    ("Zephaniah", 3, "Old Testament"),
    ("Haggai", 2, "Old Testament"),
    ("Zechariah", 14, "Old Testament"),
    ("Malachi", 4, "Old Testament"),
    # --- New Testament ---
    ("Matthew", 28, "New Testament"),
    ("Mark", 16, "New Testament"),
    ("Luke", 24, "New Testament"),
    ("John", 21, "New Testament"),
    ("Acts", 28, "New Testament"),
    ("Romans", 16, "New Testament"),
    ("1+Corinthians", 16, "New Testament"),
    ("2+Corinthians", 13, "New Testament"),
    ("Galatians", 6, "New Testament"),
    ("Ephesians", 6, "New Testament"),
    ("Philippians", 4, "New Testament"),
    ("Colossians", 4, "New Testament"),
    ("1+Thessalonians", 5, "New Testament"),
    ("2+Thessalonians", 3, "New Testament"),
    ("1+Timothy", 6, "New Testament"),
    ("2+Timothy", 4, "New Testament"),
    ("Titus", 3, "New Testament"),
    ("Philemon", 1, "New Testament"),
    ("Hebrews", 13, "New Testament"),
    ("James", 5, "New Testament"),
    ("1+Peter", 5, "New Testament"),
    ("2+Peter", 3, "New Testament"),
    ("1+John", 5, "New Testament"),
    ("2+John", 1, "New Testament"),
    ("3+John", 1, "New Testament"),
    ("Jude", 1, "New Testament"),
    ("Revelation", 22, "New Testament"),
]

BASE_URL = "https://bible-api.com"
OUTPUT_FILE = "kjv_bible.json"


def fetch_chapter(book_url_name: str, chapter: int, retries: int = 3) -> list:
    """
    Fetch a single chapter from bible-api.com.
    Returns: [{"verse": 1, "text": "..."}, ...]
    Retries up to `retries` times on failure with backoff.
    """
    url = f"{BASE_URL}/{book_url_name}+{chapter}?translation=kjv"

    for attempt in range(retries):
        try:
            response = requests.get(url, timeout=15)
            response.raise_for_status()
            data = response.json()

            verses = []
            for v in data.get("verses", []):
                verses.append({
                    "verse": v["verse"],
                    "text": v["text"].strip()
                })
            return verses

        except Exception as e:
            wait = 2 ** attempt  # exponential backoff: 1s, 2s, 4s
            print(f"    [retry {attempt + 1}/{retries}] {book_url_name} ch.{chapter} — {e} (waiting {wait}s)")
            time.sleep(wait)

    print(f"  !! SKIPPED {book_url_name} chapter {chapter} after {retries} retries")
    return []


def main():
    bible = {
        "translation": "KJV",
        "full_name": "King James Version",
        "book_count": 66,
        "books": []
    }

    total_books = len(BOOKS)
    total_chapters = sum(c for _, c, _ in BOOKS)
    chapters_done = 0

    print(f"Fetching full KJV Bible ({total_books} books, {total_chapters} chapters)...\n")

    for book_index, (book_name, chapter_count, testament) in enumerate(BOOKS, 1):
        display_name = book_name.replace("+", " ")
        print(f"[{book_index}/{total_books}] {display_name} ({chapter_count} chapters)...")

        book_data = {
            "name": display_name,
            "testament": testament,
            "chapters": []
        }

        for chapter_num in range(1, chapter_count + 1):
            verses = fetch_chapter(book_name, chapter_num)
            book_data["chapters"].append({
                "chapter": chapter_num,
                "verses": verses
            })
            chapters_done += 1

            # Polite delay between requests to avoid hammering the API
            time.sleep(0.35)

        bible["books"].append(book_data)
        print(f"  ✓ {display_name} complete  ({chapters_done}/{total_chapters} chapters total)")

    # Write output
    print(f"\nSaving to {OUTPUT_FILE}...")
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(bible, f, indent=2, ensure_ascii=False)

    print(f"\n✅ Done! Full KJV Bible saved to: {OUTPUT_FILE}")
    print(f"   Books: {len(bible['books'])}")


if __name__ == "__main__":
    main()
