"""
KJV Bible Patcher
-----------------
Patches the 14 chapters that were skipped due to rate limiting.
Loads existing kjv_bible.json, fills in the missing chapters, saves back.

Usage:
    /tmp/kjv_venv/bin/python3 kjv_bible_patch.py
"""

import json
import time
import requests

# The 14 chapters that were skipped (book_name_in_json, chapter_number, url_name)
MISSING = [
    ("1 Thessalonians", 2, "1+Thessalonians"),
    ("1 Thessalonians", 3, "1+Thessalonians"),
    ("1 Thessalonians", 4, "1+Thessalonians"),
    ("Titus",           1, "Titus"),
    ("Titus",           2, "Titus"),
    ("Titus",           3, "Titus"),
    ("James",           2, "James"),
    ("James",           3, "James"),
    ("James",           4, "James"),
    ("3 John",          1, "3+John"),
    ("Jude",            1, "Jude"),
    ("Revelation",      1, "Revelation"),
    ("Revelation",      17, "Revelation"),
    ("Revelation",      18, "Revelation"),
    ("Revelation",      19, "Revelation"),
]

BASE_URL  = "https://bible-api.com"
JSON_FILE = "kjv_bible.json"


def fetch_chapter(url_name: str, chapter: int, retries: int = 5) -> list:
    url = f"{BASE_URL}/{url_name}+{chapter}?translation=kjv"
    for attempt in range(retries):
        try:
            r = requests.get(url, timeout=20)
            r.raise_for_status()
            data = r.json()
            return [{"verse": v["verse"], "text": v["text"].strip()} for v in data.get("verses", [])]
        except Exception as e:
            wait = 5 * (attempt + 1)   # 5s, 10s, 15s, 20s, 25s — gentler backoff
            print(f"  [retry {attempt+1}/{retries}] {url_name} ch.{chapter} — {e} (waiting {wait}s)")
            time.sleep(wait)
    print(f"  !! FAILED {url_name} chapter {chapter}")
    return []


def main():
    print(f"Loading {JSON_FILE}...")
    with open(JSON_FILE, "r", encoding="utf-8") as f:
        bible = json.load(f)

    # Build a quick lookup: book_name -> book dict
    book_map = {b["name"]: b for b in bible["books"]}

    total = len(MISSING)
    for i, (book_name, chapter_num, url_name) in enumerate(MISSING, 1):
        print(f"[{i}/{total}] Fetching {book_name} ch.{chapter_num}...")
        verses = fetch_chapter(url_name, chapter_num)

        if verses:
            # Find and replace the chapter in the book
            book = book_map[book_name]
            for ch in book["chapters"]:
                if ch["chapter"] == chapter_num:
                    ch["verses"] = verses
                    print(f"  ✓ Patched ({len(verses)} verses)")
                    break
        else:
            print(f"  ✗ Could not fetch — left empty")

        # Longer delay to avoid rate limiting
        time.sleep(3.0)

    print(f"\nSaving patched Bible to {JSON_FILE}...")
    with open(JSON_FILE, "w", encoding="utf-8") as f:
        json.dump(bible, f, indent=2, ensure_ascii=False)

    print("✅ Patch complete!")


if __name__ == "__main__":
    main()
